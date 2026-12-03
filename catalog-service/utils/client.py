import os
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

_health_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='auth-ping')

session = requests.Session()
retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
session.mount('http://', HTTPAdapter(max_retries=retry))
session.mount('https://', HTTPAdapter(max_retries=retry))


def call_auth_service(endpoint: str, headers: dict = None, method: str = 'GET', json: dict = None, request_id: str = None):
    """Llama a auth-service propagando X-Request-ID, con retries/backoff y timeout corto."""
    base_url = os.getenv('AUTH_SERVICE_URL', 'http://localhost:8001')
    url = base_url.rstrip('/') + endpoint

    headers = dict(headers or {})
    headers.setdefault('X-Request-ID', request_id or str(uuid.uuid4()))

    try:
        response = session.request(method, url, headers=headers, json=json, timeout=3)
        return response
    except requests.RequestException as e:
        return {'error': str(e), 'status': 503}


def _do_ping(base_url, headers, timeout):
    response = requests.get(f'{base_url.rstrip("/")}/health/', headers=headers, timeout=timeout)
    return 'reachable' if response.status_code == 200 else f'degraded ({response.status_code})'


def ping_auth_service(request_id: str = None, timeout: float = 1.0):
    """
    Chequeo rapido de disponibilidad para usar dentro de /health/.
    Sin retries/backoff a proposito: un readinessProbe/livenessProbe de K8s
    tiene un timeoutSeconds corto (por defecto 1s); si este ping heredara el
    backoff de call_auth_service, una caida de auth-service podria hacer que
    el probe de catalog-service expire y el pod se marque no-listo/reinicie,
    acoplando la salud de un servicio a la del otro.

    Se ejecuta en un hilo con limite duro de tiempo porque, en algunos entornos
    Docker, una resolucion DNS fallida puede tardar bastante mas que el
    `timeout` pasado a requests (que no siempre cubre el lookup de DNS).
    """
    base_url = os.getenv('AUTH_SERVICE_URL', 'http://localhost:8001')
    headers = {'X-Request-ID': request_id or str(uuid.uuid4())}

    future = _health_executor.submit(_do_ping, base_url, headers, timeout)
    try:
        return future.result(timeout=timeout + 0.5)
    except FutureTimeoutError:
        return 'unreachable (timeout)'
    except requests.RequestException as e:
        return f'unreachable ({e.__class__.__name__})'
