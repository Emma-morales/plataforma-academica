from django.conf import settings
from django.db import models


class Assessment(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessments",
    )
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Question(models.Model):
    class Type(models.TextChoices):
        SINGLE = "single", "Selección única"
        MULTIPLE = "multiple", "Selección múltiple"
        TEXT = "text", "Respuesta abierta"
        CODE = "code", "Programación"

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    title = models.CharField(max_length=200)
    statement = models.TextField()
    question_type = models.CharField(
        max_length=10,
        choices=Type.choices,
    )
    points = models.PositiveIntegerField(default=1)
    position = models.PositiveIntegerField(default=0)

    # Configuración para preguntas de programación
    allowed_language = models.CharField(
        max_length=10,
        choices=[
            ("python", "Python"),
            ("cpp", "C++"),
        ],
        default="python",
    )
    max_executions = models.PositiveIntegerField(default=5)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.title


class QuestionOption(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="options",
    )
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.text


class FormRecord(models.Model):
    id = models.CharField(primary_key=True, max_length=40)
    title = models.CharField(max_length=200)
    created = models.BigIntegerField(default=0)
    questions = models.JSONField(default=list)

    # Duración del examen en minutos.
    # 0 significa que no tiene límite de tiempo.
    time_limit_minutes = models.PositiveIntegerField(
        default=0,
        verbose_name="Duración en minutos"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class FormResponse(models.Model):
    form = models.ForeignKey(
        FormRecord,
        on_delete=models.CASCADE,
        related_name="responses",
    )
    participation = models.ForeignKey(
        "Participation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="responses",
    )
    data = models.JSONField(default=dict)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Respuesta a {self.form.title}"


class Participation(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "En curso"
        SUBMITTED = "submitted", "Entregada"

    form = models.ForeignKey(
        FormRecord,
        on_delete=models.CASCADE,
        related_name="participations",
    )

    student_name = models.CharField(max_length=150)
    student_id = models.CharField(max_length=30)
    email = models.EmailField(max_length=254)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )

    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["form", "student_id"],
                name="unique_student_per_form",
            )
        ]

    def __str__(self):
        return f"{self.student_name} - {self.form.title}"
