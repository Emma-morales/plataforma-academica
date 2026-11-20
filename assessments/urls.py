from django.urls import path
from . import views

app_name = "assessments"

urlpatterns = [
    path("run-code/", views.run_code, name="run_code"),
    path(
        "code-result/<str:token>/",
        views.code_result,
        name="code_result",
    ),

    path("forms-app/", views.forms_page, name="forms_page"),

    # Listar y crear formularios
    path("forms/", views.forms_api, name="forms_api"),

    # Consultar un formulario
    path(
        "forms/<str:form_id>/",
        views.form_detail_api,
        name="form_detail_api",
    ),

    # Guardar respuestas
    path(
        "forms/<str:form_id>/responses/",
        views.form_responses_api,
        name="form_responses_api",
    ),

    path(
        "forms/<str:form_id>/identify/",
        views.identify_student,
        name="identify_student",
    ),

    path(
        "forms/<str:form_id>/results/",
        views.student_results,
        name="student_results",
    ),

    path(
        "grading/",
        views.grading_list,
        name="grading_list",
    ),
    path(
        "grading/<int:response_id>/",
        views.grading_detail,
        name="grading_detail",
    ),

]
