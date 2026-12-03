# Evidencia de pruebas locales (pre-Docker/K8s)

Estas pruebas se ejecutaron corriendo ambos servicios directamente con
`manage.py runserver` contra PostgreSQL local (sin Docker todavia), para
validar la logica de negocio antes de contenedorizar.

## Health checks

```
GET http://localhost:8001/health/  -> {"status":"healthy","db":"connected","service":"auth-service"}
GET http://localhost:8002/health/  -> {"status":"healthy","db":"connected","service":"catalog-service"}
```

## Flujo completo (scripts/client.py)

```
== Registrando/autenticando contra http://localhost:8001 ==
[register] usuario "demo" creado
[login] token obtenido correctamente

== Consultando catalogo en http://localhost:8002 (con token) ==
[catalog] 200 OK, productos: []

== Consultando catalogo sin token (debe dar 401) ==
[catalog] 401 no autorizado: {'error': 'Token missing'}

== Consultando catalogo con token invalido (debe dar 403/401) ==
[catalog] respuesta inesperada 403: {"error": "Invalid token"}
```

## Creacion y listado de productos

```
create: 201 {'id': 1, 'name': 'Laptop', 'description': '16GB RAM', 'price': '2500.00', 'stock': 10, ...}
list:   200 [{'id': 1, 'name': 'Laptop', ...}]
```

## Rate limiting (429)

25 requests consecutivas al mismo endpoint (limite configurado: 20/min):

```
[200 x20, 429 x5]
```

## Validacion de credenciales

```
login con password incorrecto  -> 401 {'error': 'Credenciales invalidas'}
register con usuario duplicado -> 409 {'error': 'El usuario ya existe'}
```

## Pendiente por el equipo (parte Docker/K8s)

Las siguientes capturas de pantalla (imagenes reales) que pide la rubrica
se deben tomar **despues** de que el compañero encargado de Docker construya
las imagenes y se despliegue en Minikube/k3s:

- `kubectl get pods`
- `kubectl get svc`
- `kubectl get ingress`
- Logs de contenedores (`kubectl logs <pod>` o `docker logs`)
- Escalado en accion: `kubectl scale deployment/auth-deploy --replicas=3` +
  `kubectl get pods` mostrando las 3 replicas
- Respuesta JWT valida (puede ser captura del mismo `scripts/client.py`
  corriendo contra los servicios ya desplegados en K8s)
