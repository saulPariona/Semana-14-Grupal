import datetime

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import connection
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

User = get_user_model()


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    username = request.data.get('username', '').strip()
    password = request.data.get('password', '')

    if not username or not password:
        return Response({'error': 'username y password son requeridos'}, status=400)
    if User.objects.filter(username=username).exists():
        return Response({'error': 'El usuario ya existe'}, status=409)

    try:
        validate_password(password)
    except ValidationError as e:
        return Response({'error': e.messages}, status=400)

    user = User.objects.create_user(username=username, password=password)
    return Response({'id': user.id, 'username': user.username}, status=201)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    username = request.data.get('username', '')
    password = request.data.get('password', '')

    user = User.objects.filter(username=username).first()
    if user is None or not user.check_password(password):
        return Response({'error': 'Credenciales invalidas'}, status=401)
    if not user.is_active:
        return Response({'error': 'Usuario inactivo'}, status=403)

    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        'user_id': user.id,
        'username': user.username,
        'iat': now,
        'exp': now + datetime.timedelta(hours=settings.JWT_EXP_HOURS),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return Response({'token': token, 'token_type': 'Bearer', 'expires_in': settings.JWT_EXP_HOURS * 3600})


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        return Response({'status': 'healthy', 'db': 'connected', 'service': 'auth-service'})
    except Exception as e:
        return Response({'status': 'unhealthy', 'db': str(e), 'service': 'auth-service'}, status=503)
