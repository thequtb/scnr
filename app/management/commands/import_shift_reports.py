"""Import shift reports from CSV. Columns: date, shift_type, revenue, orders_count, notes (optional)."""

import csv
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from app.models import ShiftReport


class Command(BaseCommand):
    help = "Import shift reports from a CSV file. Columns: date (YYYY-MM-DD), shift_type (morning|evening|night), revenue, orders_count, notes (optional)."

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            type=str,
            help="Path to CSV file",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Do not write to DB",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.exists():
            raise CommandError(f"File not found: {path}")
        dry_run = options["dry_run"]
        created = 0
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                date_str = row.get("date", "").strip()
                shift_type = (row.get("shift_type", "") or "").strip().lower()
                if not date_str or not shift_type:
                    continue
                try:
                    from datetime import datetime
                    date = datetime.strptime(date_str, "%Y-%m-%d").date()
                except ValueError:
                    self.stderr.write(self.style.WARNING(f"Skipping bad date: {date_str}"))
                    continue
                if shift_type not in ("morning", "evening", "night"):
                    self.stderr.write(self.style.WARNING(f"Skipping bad shift_type: {shift_type}"))
                    continue
                revenue = Decimal(row.get("revenue", "0") or "0")
                orders_count = int(row.get("orders_count", "0") or "0")
                notes = (row.get("notes", "") or "").strip() or None
                if not dry_run:
                    ShiftReport.objects.create(
                        date=date,
                        shift_type=shift_type,
                        revenue=revenue,
                        orders_count=orders_count,
                        notes=notes,
                    )
                created += 1
        self.stdout.write(self.style.SUCCESS(f"{'Would create' if dry_run else 'Created'} {created} shift report(s)."))
