from django.db import connection
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from utils.client import ping_auth_service

from .models import Product
from .serializers import ProductSerializer


class CatalogRateThrottle(AnonRateThrottle):
    rate = '20/min'


@api_view(['GET', 'POST'])
@throttle_classes([CatalogRateThrottle])
def product_list(request):
    if request.method == 'POST':
        serializer = ProductSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    products = Product.objects.all().order_by('id')
    serializer = ProductSerializer(products, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@throttle_classes([CatalogRateThrottle])
def product_detail(request, pk):
    try:
        product = Product.objects.get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': 'Producto no encontrado'}, status=404)
    return Response(ProductSerializer(product).data)


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    """
    Chequea la DB propia (determina el status/codigo HTTP, usado por probes de K8s)
    y reporta el estado de auth-service como dependencia informativa. No se usa
    auth-service para decidir readiness: acoplar el health check de catalog-service
    al de auth-service convertiria una dependencia async (JWT stateless) en una
    sincrona, propagando caidas de un servicio al otro.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        db_ok, db_status = True, 'connected'
    except Exception as e:
        db_ok, db_status = False, str(e)

    auth_dependency = ping_auth_service(request_id=getattr(request, 'request_id', None))

    payload = {
        'status': 'healthy' if db_ok else 'unhealthy',
        'db': db_status,
        'dependencies': {'auth-service': auth_dependency},
        'service': 'catalog-service',
    }
    return Response(payload, status=200 if db_ok else 503)
