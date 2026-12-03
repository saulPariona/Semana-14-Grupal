"""
Cliente de prueba end-to-end del Ecosistema de Microservicios (Auth + Catalogo).

Flujo:
  1. Registra un usuario en auth-service (ignora 409 si ya existe).
  2. Hace login y obtiene el JWT.
  3. Consulta el catalogo en catalog-service usando el token.
  4. Reporta como maneja 401 (sin token / token invalido), 429 (rate limit)
     y 503 (servicio no disponible).

Uso:
  python scripts/client.py
  AUTH_URL=http://localhost:8001 CATALOG_URL=http://localhost:8002 python scripts/client.py
"""

import os
import sys
import uuid

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

AUTH_URL = os.getenv('AUTH_URL', 'http://localhost:8001')
CATALOG_URL = os.getenv('CATALOG_URL', 'http://localhost:8002')
USERNAME = os.getenv('DEMO_USER', 'demo')
PASSWORD = os.getenv('DEMO_PASSWORD', 'DemoPass123!')

session = requests.Session()
retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
session.mount('http://', HTTPAdapter(max_retries=retry))


def new_request_id():
    return str(uuid.uuid4())


def register(username, password):
    r = session.post(
        f'{AUTH_URL}/register/',
        json={'username': username, 'password': password},
        headers={'X-Request-ID': new_request_id()},
        timeout=5,
    )
    if r.status_code == 201:
        print(f'[register] usuario "{username}" creado')
    elif r.status_code == 409:
        print(f'[register] usuario "{username}" ya existia, se continua')
    else:
        print(f'[register] respuesta inesperada {r.status_code}: {r.text}')


def login(username, password):
    r = session.post(
        f'{AUTH_URL}/login/',
        json={'username': username, 'password': password},
        headers={'X-Request-ID': new_request_id()},
        timeout=5,
    )
    if r.status_code == 200:
        token = r.json()['token']
        print('[login] token obtenido correctamente')
        return token
    if r.status_code == 401:
        print('[login] credenciales invalidas (401)')
    else:
        print(f'[login] error inesperado {r.status_code}: {r.text}')
    return None


def get_catalog(token):
    headers = {'X-Request-ID': new_request_id()}
    if token:
        headers['Authorization'] = f'Bearer {token}'

    try:
        r = session.get(f'{CATALOG_URL}/catalog/products/', headers=headers, timeout=5)
    except requests.RequestException as e:
        print(f'[catalog] no se pudo contactar catalog-service (503 simulado): {e}')
        return

    if r.status_code == 200:
        print(f'[catalog] 200 OK, productos: {r.json()}')
    elif r.status_code == 401:
        print(f'[catalog] 401 no autorizado: {r.json()}')
    elif r.status_code == 429:
        print(f'[catalog] 429 rate limit alcanzado: {r.text}')
    elif r.status_code == 503:
        print(f'[catalog] 503 servicio no disponible: {r.text}')
    else:
        print(f'[catalog] respuesta inesperada {r.status_code}: {r.text}')


def main():
    print(f'== Registrando/autenticando contra {AUTH_URL} ==')
    register(USERNAME, PASSWORD)
    token = login(USERNAME, PASSWORD)

    print(f'\n== Consultando catalogo en {CATALOG_URL} (con token) ==')
    get_catalog(token)

    print('\n== Consultando catalogo sin token (debe dar 401) ==')
    get_catalog(None)

    print('\n== Consultando catalogo con token invalido (debe dar 403/401) ==')
    get_catalog('token-invalido')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(1)
