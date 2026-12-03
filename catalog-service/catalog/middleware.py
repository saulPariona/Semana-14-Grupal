import uuid

import jwt
from django.conf import settings
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

PUBLIC_PATHS = ('/health/', '/admin/')


class RequestIDMiddleware:
    """Propaga X-Request-ID entrante o genera uno nuevo para tracing entre servicios."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = request.headers.get('X-Request-ID', str(uuid.uuid4()))
        response = self.get_response(request)
        response['X-Request-ID'] = request.request_id
        return response


class JWTAuthMiddleware(MiddlewareMixin):
    """Valida el JWT emitido por auth-service en cada request protegida."""

    def process_request(self, request):
        if request.path.startswith(PUBLIC_PATHS):
            return None

        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return JsonResponse({'error': 'Token missing'}, status=401)

        token = auth_header.split(' ')[1]
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            request.user_id = payload.get('user_id')
            request.username = payload.get('username')
        except jwt.ExpiredSignatureError:
            return JsonResponse({'error': 'Token expired'}, status=401)
        except jwt.InvalidTokenError:
            return JsonResponse({'error': 'Invalid token'}, status=403)

        return None
