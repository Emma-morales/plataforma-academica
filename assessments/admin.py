from django.contrib import admin

from .models import FormRecord, FormResponse, Participation


@admin.register(FormRecord)
class FormRecordAdmin(admin.ModelAdmin):
    list_display = ("title", "created_at")
    search_fields = ("title",)


@admin.register(Participation)
class ParticipationAdmin(admin.ModelAdmin):
    list_display = (
        "student_name",
        "student_id",
        "email",
        "form",
        "status",
        "started_at",
    )

    list_filter = ("form", "status")
    search_fields = (
        "student_name",
        "student_id",
        "email",
    )


@admin.register(FormResponse)
class FormResponseAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "form",
        "participation",
        "submitted_at",
    )

    list_filter = ("form", "submitted_at")
    search_fields = (
        "participation__student_name",
        "participation__student_id",
    )