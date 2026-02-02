# Add shift report fields (daily_revenue style): sheet_name, shift_label, reported_total, factual_total, pc_revenue, bar_revenue, ps_sessions_total

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('app', '0005_create_sudo_group'),
    ]

    operations = [
        migrations.AddField(
            model_name='shiftreport',
            name='sheet_name',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='shiftreport',
            name='shift_label',
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AddField(
            model_name='shiftreport',
            name='reported_total',
            field=models.IntegerField(default=0),
        ),
        migrations.AddField(
            model_name='shiftreport',
            name='factual_total',
            field=models.IntegerField(default=0),
        ),
        migrations.AddField(
            model_name='shiftreport',
            name='pc_revenue',
            field=models.IntegerField(default=0),
        ),
        migrations.AddField(
            model_name='shiftreport',
            name='bar_revenue',
            field=models.IntegerField(default=0),
        ),
        migrations.AddField(
            model_name='shiftreport',
            name='ps_sessions_total',
            field=models.IntegerField(default=0),
        ),
    ]
