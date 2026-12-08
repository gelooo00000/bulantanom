"""
Creates the accounts the Playwright end-to-end tests (e2e/) sign in with.

Refuses to run unless the database is the throwaway SQLite one the E2E run
uses (DB_ENGINE=sqlite), so these known passwords can never land in the real
MySQL or Neon database.
"""

import json
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import AccountStatus, User, UserRole
from plants.models import Crop, Plant

PASSWORD = "E2e-Password-2026!"

ACCOUNTS = [
    ("e2e-admin@example.com", "Ana", "Admin", UserRole.ADMIN),
    ("e2e-lgu@example.com", "Lito", "Officer", UserRole.LGU_OFFICER),
    ("e2e-farmer@example.com", "Juan", "Farmer", UserRole.FARMER),
    ("e2e-other-farmer@example.com", "Maria", "Neighbor", UserRole.FARMER),
    ("e2e-throttle@example.com", "Pedro", "Guesser", UserRole.FARMER),
]


class Command(BaseCommand):
    help = "Create the end-to-end test accounts (E2E SQLite database only)."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="Write the seeded ids to this JSON file.")

    def handle(self, *args, **options):
        engine = settings.DATABASES["default"]["ENGINE"]
        if not engine.endswith("sqlite3"):
            raise CommandError("seed_e2e only runs on the E2E SQLite database (DB_ENGINE=sqlite).")

        for email, first, last, role in ACCOUNTS:
            user, _ = User.objects.update_or_create(
                email=email,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "account_status": AccountStatus.APPROVED,
                    "email_verified": True,
                    "is_staff": role == UserRole.ADMIN,
                    "is_superuser": role == UserRole.ADMIN,
                },
            )
            user.set_password(PASSWORD)
            user.save()

        # A plant that belongs to someone else, for the access-control test.
        other = User.objects.get(email="e2e-other-farmer@example.com")
        crop = Crop.objects.order_by("name").first()
        if crop is None:
            raise CommandError("The crop catalog is empty; run migrate first.")
        plant, _ = Plant.objects.get_or_create(
            farmer=other,
            crop=crop,
            defaults={"planting_date": date.today() - timedelta(days=10)},
        )

        if options["output"]:
            Path(options["output"]).write_text(
                json.dumps({"password": PASSWORD, "otherFarmerPlantId": plant.pk}),
                encoding="utf-8",
            )
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(ACCOUNTS)} E2E accounts."))
