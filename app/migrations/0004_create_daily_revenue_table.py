# Migration: create daily_revenue (and expense) for c322-cli import target.
# Unmanaged Django model DailyRevenue reads from this table; c322-cli writes to it.
# PostgreSQL only; no-op for SQLite.

from django.db import migrations, connection


def create_daily_revenue_tables(apps, schema_editor):
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS daily_revenue (
                id SERIAL PRIMARY KEY,
                sheet_name VARCHAR(255) NOT NULL UNIQUE,
                shift_date DATE NOT NULL,
                shift_label VARCHAR(64) NULL,
                reported_total INTEGER NOT NULL DEFAULT 0,
                factual_total INTEGER NOT NULL DEFAULT 0,
                pc_revenue INTEGER NOT NULL DEFAULT 0,
                bar_revenue INTEGER NOT NULL DEFAULT 0,
                ps_sessions_total INTEGER NOT NULL DEFAULT 0
            );
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS daily_revenue_shift_date_idx
            ON daily_revenue (shift_date);
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS expense (
                id SERIAL PRIMARY KEY,
                daily_revenue_id INTEGER NOT NULL
                    REFERENCES daily_revenue(id) ON DELETE CASCADE,
                name VARCHAR(255) NOT NULL,
                amount INTEGER NOT NULL
            );
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS expense_name_idx ON expense (name);
        """)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("app", "0003_add_shift_report"),
    ]

    operations = [
        migrations.RunPython(create_daily_revenue_tables, noop),
    ]
