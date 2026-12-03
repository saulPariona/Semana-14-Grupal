from django.contrib.auth.hashers import make_password
from django.db import migrations

DEMO_USERNAME = 'demo'
DEMO_PASSWORD = 'DemoPass123!'


def seed_demo_user(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    User.objects.get_or_create(
        username=DEMO_USERNAME,
        defaults={'password': make_password(DEMO_PASSWORD)},
    )


def remove_demo_user(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    User.objects.filter(username=DEMO_USERNAME).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(seed_demo_user, remove_demo_user),
    ]
