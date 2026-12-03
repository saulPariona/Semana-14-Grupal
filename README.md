# Integrantes

- Pariona Ramos Saul Anibal
- Vivnaco Solano Jackeiline

# Ecosistema de Microservicios: Auth + Catálogo

Este repositorio corresponde a la práctica grupal de la Semana 14 del curso
IS093A - Desarrollo de Aplicaciones Web. La solución está compuesta por dos
servicios Django separados (`auth-service` y `catalog-service`), cada uno con
su propia base de datos. Ambos se comunican mediante JWT y se ejecutan en
contenedores Docker, con Kubernetes como plataforma de orquestación.

## Diagrama de arquitectura

```mermaid
flowchart LR
    Client["Cliente externo\n(scripts/client.py / Postman)"]

    subgraph Cluster["Kubernetes / docker-compose"]
        Ingress["Ingress\n(nginx)"]

        subgraph AuthPod["auth-service (2+ pods)"]
            Auth["Django\n/register /login /health"]
        end

        subgraph CatalogPod["catalog-service (2+ pods)"]
            Catalog["Django\nJWTAuthMiddleware\n/catalog/products /health"]
        end

        AuthSvc["Service: auth-svc"]
        CatalogSvc["Service: catalog-svc"]

        AuthDB[("PostgreSQL\nauthdb")]
        CatalogDB[("PostgreSQL\ncatalogdb")]
    end

    Client -->|HTTPS| Ingress
    Ingress -->|"/auth/*"| AuthSvc --> Auth
    Ingress -->|"/catalog/*"| CatalogSvc --> Catalog
    Catalog -->|"GET /health/ (valida token, X-Request-ID)"| AuthSvc
    Auth --> AuthDB
    Catalog --> CatalogDB
```

- **Separación de servicios**: cada aplicación mantiene su propia base de
  datos (`authdb` y `catalogdb`), sus migraciones y su archivo `.env`. No se
  comparten modelos ni código entre los servicios.
- **Validación y comunicación**: para evitar depender de una llamada síncrona
  a `auth-service` en cada solicitud, `catalog-service` verifica los JWT de
  forma local usando el mismo `JWT_SECRET`. En Kubernetes, este secreto se
  comparte mediante un recurso Secret, no dentro del código. Cuando es
  necesario, `catalog-service/utils/client.py` puede comunicarse con
  `auth-service` usando reintentos y espera progresiva (backoff).

## Matriz de comunicación

| Origen | Destino | Método | Endpoint | Headers | Timeout | Retry policy |
|---|---|---|---|---|---|---|
| Cliente externo | auth-service | POST | `/register/` | `Content-Type: application/json`, `X-Request-ID` | 5s | 3 intentos, backoff 0.5s, en 500/502/503/504 |
| Cliente externo | auth-service | POST | `/login/` | `Content-Type: application/json`, `X-Request-ID` | 5s | 3 intentos, backoff 0.5s |
| Cliente externo | auth-service | GET | `/health/` | `X-Request-ID` | 3s | sin retry (probe) |
| Cliente externo | catalog-service | GET/POST | `/catalog/products/` | `Authorization: Bearer <jwt>`, `X-Request-ID` | 5s | 3 intentos, backoff 0.5s |
| Cliente externo | catalog-service | GET | `/health/` | `X-Request-ID` | 3s | sin retry (probe) |
| catalog-service | auth-service | GET/POST | variable (`utils/client.py`) | `X-Request-ID` propagado o generado | 3s | 3 intentos, backoff 0.5s, en 500/502/503/504 |

**Respuestas de error contempladas por el cliente** (`scripts/client.py`):

- `401` → no se proporcionó un token, este venció o las credenciales no son válidas.
- `403` → el token tiene una firma o un formato incorrectos.
- `429` → se superó el límite de solicitudes (`20/min` en `catalog-service`).
- `503` → el servicio no está disponible o `/health/` indica que la base de datos
  no responde.

## Estructura del repositorio

```
auth-service/       # Django: registro, login, emisión de JWT, /health/
catalog-service/     # Django: catálogo de productos, valida JWT, /health/
k8s/                 # Manifests: Deployment, Service, Ingress, ConfigMap, Secret
scripts/client.py    # Cliente de validación end-to-end (login + consumo catálogo)
docker-compose.yml   # (a cargo del compañero de Contenedores)
```

## Datos de ejemplo incluidos

Las migraciones de datos cargan automáticamente ejemplos para ambos servicios
(`accounts/migrations/0001_seed_demo_user.py` y
`catalog/migrations/0002_seed_products.py`), por lo que no hace falta
introducirlos manualmente:

- **Cuenta de demostración**: `demo` / `DemoPass123!`, disponible al iniciar
  las aplicaciones.
- **Productos**: cinco artículos de muestra: laptop, mouse, teclado, monitor
  y webcam.

## Ejecución local para desarrollo (sin Docker)

Antes de comenzar, asegúrate de tener PostgreSQL en funcionamiento en tu
equipo.

```bash
# 1. Crear roles y bases de datos
psql -U postgres -c "CREATE ROLE authuser LOGIN PASSWORD 'authpass';"
psql -U postgres -c "CREATE ROLE cataloguser LOGIN PASSWORD 'catalogpass';"
psql -U postgres -c "CREATE DATABASE authdb OWNER authuser;"
psql -U postgres -c "CREATE DATABASE catalogdb OWNER cataloguser;"

# 2. auth-service
cd auth-service
python -m venv venv && venv/Scripts/activate  # o source venv/bin/activate en Linux/Mac
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 8001

# 3. catalog-service (en otra terminal)
cd catalog-service
python -m venv venv && venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 8002

# 4. Ejecutar una prueba del flujo completo (en otra terminal)
pip install -r scripts/requirements.txt
python scripts/client.py
```

El script `scripts/client.py` crea una cuenta de demostración, inicia sesión,
recibe un JWT y consulta el catálogo. También permite observar las respuestas
cuando no se envía un token o se utiliza uno inválido. Para ver una muestra
real de la salida, consulta [`docs/evidencia-local.md`](docs/evidencia-local.md).

## Despliegue con Docker y Kubernetes

Después de generar las imágenes `auth-service:latest` y
`catalog-service:latest`, puedes levantar el entorno local con Docker Compose
o desplegar los recursos en Minikube/k3s:

```bash
# Entorno de desarrollo con Docker Compose
docker-compose up --build

# Cargar las imágenes y desplegar en Minikube/k3s
minikube image load auth-service:latest
minikube image load catalog-service:latest
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret-auth.yaml -f k8s/secret-catalog.yaml
kubectl apply -f k8s/deployment-auth.yaml -f k8s/deployment-catalog.yaml
kubectl apply -f k8s/service-auth.yaml -f k8s/service-catalog.yaml
kubectl apply -f k8s/ingress.yaml

kubectl get pods
kubectl get svc
kubectl get ingress

# Comprobar el escalado horizontal
kubectl scale deployment/auth-deploy --replicas=3
kubectl get pods -w
```

## Consideraciones técnicas

**¿Cuándo se justifica un monolito vs microservicios?**
Un monolito suele ser una opción adecuada para un equipo reducido, cuando los
límites del dominio todavía no están bien definidos y se prioriza entregar
funcionalidades rápidamente. En ese escenario, mantener redes, consistencia
distribuida y procesos CI/CD separados puede agregar trabajo sin aportar
suficiente valor, especialmente si hay un solo equipo y un modelo de datos
común. En cambio, los microservicios resultan útiles cuando áreas distintas
del negocio —como identidad y catálogo en este proyecto— tienen necesidades,
cargas o ritmos de cambio propios y deben desplegarse o escalarse de manera
independiente.

**¿Qué falla primero si se omite el `readinessProbe`?**
Si no se configura un `readinessProbe`, Kubernetes puede marcar el pod como
disponible tan pronto como arranque el contenedor, incluso si Django/Gunicorn
aún está iniciándose o la base de datos no acepta conexiones. En consecuencia,
el Service podría dirigir solicitudes a una instancia que todavía no está
preparada, provocando errores 500/502 o tiempos de espera. Esto es más
probable durante una actualización gradual (rollout), cuando las instancias
nuevas podrían recibir tráfico antes de estar listas.

**¿Cómo escala Kubernetes sin downtime?**
Kubernetes realiza actualizaciones progresivas (rolling updates): crea pods
nuevos por etapas, según `maxSurge`, mientras las instancias anteriores
continúan atendiendo solicitudes. Los pods antiguos se retiran de acuerdo con
`maxUnavailable` cuando los nuevos superan su `readinessProbe`. Al ajustar la
cantidad de réplicas con `kubectl scale --replicas=N`, el Service mantiene
actualizada su lista de endpoints (Endpoints/EndpointSlice). Para evitar
interrupciones, la aplicación también debe cerrar de forma ordenada: recibir
SIGTERM, terminar las conexiones activas y luego finalizar antes de eliminar
el pod anterior.

## Capturas de pantalla

Consulta [`docs/screenshots/`](docs/screenshots/). Las capturas se agregarán
cuando el equipo complete el despliegue en Minikube/k3s; se incluirán vistas
de `kubectl get pods/svc/ingress`, registros, escalado y una respuesta con un
JWT válido.
