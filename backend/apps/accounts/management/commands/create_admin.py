import getpass
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Create the first admin user from env vars (ADMIN_EMAIL/ADMIN_PASSWORD) or prompts."

    def handle(self, *args, **options):
        email = (os.getenv("ADMIN_EMAIL") or input("Admin email: ")).strip().lower()
        if not email:
            raise CommandError("Admin email is required.")

        if User.objects.filter(email=email).exists():
            raise CommandError(f"A user with email '{email}' already exists.")

        full_name = (os.getenv("ADMIN_NAME") or "").strip()
        if not full_name:
            full_name = input("Full name [Store Admin]: ").strip() or "Store Admin"

        password = os.getenv("ADMIN_PASSWORD")
        if not password:
            password = getpass.getpass("Admin password: ")
            confirm = getpass.getpass("Confirm password: ")
            if password != confirm:
                raise CommandError("Passwords do not match.")

        preview = User(email=email, full_name=full_name)
        try:
            validate_password(password, user=preview)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages))

        user = User.objects.create_superuser(
            email=email,
            password=password,
            full_name=full_name,
        )
        self.stdout.write(self.style.SUCCESS(f"Created admin account: {user.email}"))
