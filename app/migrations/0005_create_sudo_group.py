# Create sudo group for full access (dashboard, shift reports, products, orders)

from django.db import migrations


def create_sudo_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.get_or_create(name="sudo")


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("app", "0004_create_daily_revenue_table"),
    ]

    operations = [
        migrations.RunPython(create_sudo_group, noop),
    ]
