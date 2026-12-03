from django.db import migrations

SAMPLE_PRODUCTS = [
    {'name': 'Laptop Lenovo ThinkPad', 'description': '16GB RAM, 512GB SSD', 'price': '2500.00', 'stock': 10},
    {'name': 'Mouse inalambrico', 'description': 'Ergonomico, USB-C', 'price': '45.90', 'stock': 50},
    {'name': 'Teclado mecanico', 'description': 'Switches rojos, retroiluminado', 'price': '180.00', 'stock': 25},
    {'name': 'Monitor 27" 4K', 'description': 'IPS, 60Hz', 'price': '899.00', 'stock': 8},
    {'name': 'Webcam HD', 'description': '1080p, microfono integrado', 'price': '120.50', 'stock': 30},
]


def seed_products(apps, schema_editor):
    Product = apps.get_model('catalog', 'Product')
    for data in SAMPLE_PRODUCTS:
        Product.objects.get_or_create(name=data['name'], defaults=data)


def remove_products(apps, schema_editor):
    Product = apps.get_model('catalog', 'Product')
    Product.objects.filter(name__in=[p['name'] for p in SAMPLE_PRODUCTS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_products, remove_products),
    ]
