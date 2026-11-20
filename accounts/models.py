
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        TEACHER = "teacher", "Profesor"
        STUDENT = "student", "Estudiante"

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.STUDENT,
        verbose_name="Rol"
    )

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
