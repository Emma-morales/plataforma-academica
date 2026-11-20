
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea la cuenta inicial del profesor en producción."

    def handle(self, *args, **options):
        username = os.getenv("BOOTSTRAP_TEACHER_USERNAME")
        password = os.getenv("BOOTSTRAP_TEACHER_PASSWORD")

        if not username and not password:
            self.stdout.write("No se solicitó crear ningún profesor.")
            return

        if not username or not password:
            raise CommandError(
                "Faltan las variables de usuario o contraseña."
            )

        User = get_user_model()

        user, created = User.objects.get_or_create(
            username=username
        )

        user.first_name = "Juan David"
        user.last_name = "Velasquez Bran"
        user.role = "teacher"
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)

        user.save()

        action = "creada" if created else "actualizada"

        self.stdout.write(
            self.style.SUCCESS(
                f"Cuenta de profesor {action} correctamente."
            )
        )
