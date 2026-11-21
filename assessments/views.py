import json
import os
import requests

from django.http import JsonResponse
from django.views.decorators.http import (
    require_POST,
    require_GET,
    require_http_methods,
)

from django.views.decorators.csrf import ensure_csrf_cookie
from .models import FormRecord, FormResponse
from django.views.decorators.http import require_http_methods

from django.shortcuts import render, redirect
from django.contrib import messages
from .models import FormRecord, FormResponse, Participation
from django.utils import timezone

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from functools import wraps

from django.http import Http404

from decimal import Decimal, InvalidOperation

from datetime import timedelta


def teacher_required(view_func):
    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if request.user.role != "teacher":
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return wrapper


@teacher_required
def grading_list(request):
    responses = (
        FormResponse.objects
        .filter(participation__status=Participation.Status.SUBMITTED)
        .select_related("form", "participation")
        .order_by("-submitted_at")
    )

    # Filtrar por un examen concreto si se recibe su identificador.
    form_id = request.GET.get("form")

    if form_id:
        responses = responses.filter(form__id=form_id)

    for response in responses:
        response.grading_status = response.data.get(
            "grading_status", "pending"
        )

        score = response.data.get("score", {})

        response.final_score = (
            f"{score.get('earned_points', 0)} / "
            f"{score.get('total_points', 0)}"
            if response.grading_status == "graded"
            else "Pendiente"
        )

    return render(
        request,
        "assessments/grading_list.html",
        {
            "responses": responses,
            "selected_form_id": form_id,
        },
    )


@teacher_required
def grading_detail(request, response_id):
    try:
        response = FormResponse.objects.select_related(
            "form", "participation"
        ).get(pk=response_id)
    except FormResponse.DoesNotExist:
        raise Http404("La entrega no existe.")

    # Comprobar si la entrega ya fue calificada.
    is_graded = (
            response.data.get("grading_status") == "graded"
    )

    # Permitir edición únicamente cuando se solicita explícitamente.
    edit_mode = is_graded and (
            request.GET.get("edit") == "1"
            or request.POST.get("edit_mode") == "1"
    )

    # Bloquear modificaciones si no se ha habilitado la edición.
    if request.method == "POST" and is_graded and not edit_mode:
        return redirect(
            "assessments:grading_detail",
            response_id=response.pk,
        )

    questions = {
        question["id"]: question
        for question in response.form.questions
    }

    answers_for_review = []

    for answer in response.data.get("answers", []):
        question = questions.get(answer["question"], {})

        answers_for_review.append({
            **answer,
            "question_text": question.get(
                "text", "Pregunta no encontrada"
            ),
            "question_type": question.get("type", ""),
            "question_image": question.get("image", ""),
        })

    if request.method == "POST":
        errors = []
        manual_total = Decimal("0")

        for answer in answers_for_review:
            if answer.get("correct") is not None:
                continue

            question_id = answer["question"]

            points_value = request.POST.get(
                f"manual_points_{question_id}", ""
            ).strip()

            feedback = request.POST.get(
                f"feedback_{question_id}", ""
            ).strip()

            try:
                points = Decimal(points_value)

                if not points.is_finite():
                    raise InvalidOperation

                max_points = Decimal(
                    str(answer["max_points"])
                )

                if points < 0 or points > max_points:
                    errors.append(
                        f"El puntaje de {answer['question_text']} "
                        f"debe estar entre 0 y {max_points}."
                    )
                    continue

            except (InvalidOperation, ValueError):
                errors.append(
                    f"Ingresa un puntaje válido para "
                    f"{answer['question_text']}."
                )
                continue

            answer["manual_points"] = float(points)
            answer["earned_points"] = float(points)
            answer["feedback"] = feedback
            answer["reviewed"] = True

            manual_total += points

        if not errors:
            auto_total = sum(
                Decimal(str(answer.get("earned_points") or 0))
                for answer in answers_for_review
                if answer.get("correct") is not None
            )

            total_points = Decimal(
                str(response.data["score"]["total_points"])
            )

            final_total = auto_total + manual_total

            data = response.data.copy()

            data["answers"] = [
                {
                    key: value
                    for key, value in answer.items()
                    if key not in (
                    "question_text",
                    "question_type",
                )
                }
                for answer in answers_for_review
            ]

            data["score"] = {
                "auto_earned_points": float(auto_total),
                "manual_earned_points": float(manual_total),
                "earned_points": float(final_total),
                "total_points": float(total_points),
            }

            data["grading_status"] = "graded"
            data["graded_at"] = timezone.now().isoformat()

            response.data = data
            response.save(update_fields=["data"])

            # Volver al modo de solo lectura.
            return redirect(
                "assessments:grading_detail",
                response_id=response.pk,
            )

        return render(
            request,
            "assessments/grading_detail.html",
            {
                "response": response,
                "answers_for_review": answers_for_review,
                "grading_errors": errors,
                "is_graded": is_graded,
                "edit_mode": edit_mode,
            },
        )

    return render(
        request,
        "assessments/grading_detail.html",
        {
            "response": response,
            "answers_for_review": answers_for_review,
            "is_graded": is_graded,
            "edit_mode": edit_mode,
        },
    )


JUDGE0_URL = os.getenv(
    "JUDGE0_URL",
    "https://ce.judge0.com"
)


@ensure_csrf_cookie
def forms_page(request):
    return render(request, "assessments/form.html")


@require_POST
def run_code(request):
    code = request.POST.get("code", "").strip()
    language = request.POST.get("language", "python")

    if not code:
        return JsonResponse(
            {"error": "Escribe algún código."},
            status=400
        )

    languages = {
        "python": 71,
        "cpp": 54,
    }

    if language not in languages:
        return JsonResponse(
            {"error": "Lenguaje no permitido."},
            status=400
        )

    payload = {
        "source_code": code,
        "language_id": languages[language],
        "stdin": request.POST.get("stdin", ""),
        "cpu_time_limit": 3,
        "memory_limit": 128000,
    }

    try:
        response = requests.post(
            f"{JUDGE0_URL}/submissions/",
            params={"base64_encoded": "false"},
            json=payload,
            timeout=15
        )
        response.raise_for_status()
        return JsonResponse(response.json())

    except requests.RequestException:
        return JsonResponse(
            {"error": "No fue posible conectar con Judge0."},
            status=502
        )


@require_GET
def code_result(request, token):
    try:
        response = requests.get(
            f"{JUDGE0_URL}/submissions/{token}",
            params={
                "base64_encoded": "false",
                "fields": (
                    "stdout,stderr,compile_output,"
                    "message,status,token,time,memory"
                ),
            },
            timeout=10
        )
        response.raise_for_status()
        return JsonResponse(response.json())

    except requests.RequestException:
        return JsonResponse(
            {"error": "No fue posible consultar el resultado."},
            status=502
        )


def serialize_form(form):
    return {
        "id": form.id,
        "title": form.title,
        "created": form.created,
        "questions": form.questions,
        "time_limit_minutes": form.time_limit_minutes,
    }


def serialize_form_for_student(form):
    questions = []

    for question in form.questions:
        safe_question = {
            key: value
            for key, value in question.items()
            if key != "correct"
        }

        questions.append(safe_question)

    return {
        "id": form.id,
        "title": form.title,
        "created": form.created,
        "questions": questions,
        "time_limit_minutes": form.time_limit_minutes,
    }


@teacher_required
@require_http_methods(["GET", "POST"])
def forms_api(request):
    # Listar formularios existentes
    if request.method == "GET":
        forms = FormRecord.objects.order_by("-created_at")
        return JsonResponse(
            [serialize_form(form) for form in forms],
            safe=False,
        )

    # Crear un formulario nuevo
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "El JSON enviado no es válido."},
            status=400,
        )

    form_id = payload.get("id")
    title = payload.get("title")
    questions = payload.get("questions")

    time_limit_minutes = payload.get("time_limit_minutes", 0)

    if (
            isinstance(time_limit_minutes, bool)
            or not isinstance(time_limit_minutes, int)
            or time_limit_minutes < 0
    ):
        return JsonResponse(
            {"error": "La duración debe ser un número entero igual o mayor que cero."},
            status=400,
        )

    if (
            not isinstance(form_id, str)
            or not form_id.strip()
            or len(form_id) > 40
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(questions, list)
            or not questions
    ):
        return JsonResponse(
            {"error": "Faltan datos válidos del formulario."},
            status=400,
        )

    if FormRecord.objects.filter(pk=form_id).exists():
        return JsonResponse(
            {"error": "Este formulario ya existe."},
            status=409,
        )

    form = FormRecord.objects.create(
        id=form_id,
        title=title.strip()[:200],
        created=payload.get("created", 0),
        questions=questions,
        time_limit_minutes=time_limit_minutes,
    )

    return JsonResponse(serialize_form(form), status=201)


@require_GET
def form_detail_api(request, form_id):
    try:
        form = FormRecord.objects.get(pk=form_id)
    except FormRecord.DoesNotExist:
        return JsonResponse(
            {"error": "Formulario no encontrado."},
            status=404,
        )

    data = serialize_form_for_student(form)

    # Si el examen tiene límite de tiempo, recuperar la participación.
    if form.time_limit_minutes > 0:
        participation_id = request.session.get(
            f"participation_{form.id}"
        )

        if not participation_id:
            return JsonResponse(
                {"error": "No tienes una sesión de estudiante válida."},
                status=403,
            )

        try:
            participation = Participation.objects.get(
                pk=participation_id,
                form=form,
            )
        except Participation.DoesNotExist:
            return JsonResponse(
                {"error": "No se encontró tu participación."},
                status=403,
            )

        deadline = (
            participation.started_at
            + timedelta(minutes=form.time_limit_minutes)
        )

        remaining_seconds = max(
            0,
            int((deadline - timezone.now()).total_seconds())
        )

        data["remaining_seconds"] = remaining_seconds
    else:
        data["remaining_seconds"] = None

    return JsonResponse(data)

@require_POST
def form_responses_api(request, form_id):
    try:
        form = FormRecord.objects.get(pk=form_id)
    except FormRecord.DoesNotExist:
        return JsonResponse(
            {"error": "Evaluación no encontrada."},
            status=404,
        )

    participation_id = request.session.get(
        f"participation_{form.id}"
    )

    if not participation_id:
        return JsonResponse(
            {"error": "Debes identificarte antes de responder."},
            status=403,
        )

    try:
        participation = Participation.objects.get(
            pk=participation_id,
            form=form,
        )
    except Participation.DoesNotExist:
        return JsonResponse(
            {"error": "La participación no es válida."},
            status=403,
        )

    if participation.status == Participation.Status.SUBMITTED:
        return JsonResponse(
            {"error": "Esta evaluación ya fue entregada."},
            status=403,
        )

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "El JSON enviado no es válido."},
            status=400,
        )

    if not isinstance(payload, dict):
        return JsonResponse(
            {"error": "Los datos enviados no son válidos."},
            status=400,
        )

    # Validar límite de tiempo desde el servidor.
    if form.time_limit_minutes > 0:
        deadline = (
            participation.started_at
            + timedelta(minutes=form.time_limit_minutes)
        )

        now = timezone.now()
        auto_submit = payload.get("auto_submit") is True

        if now > deadline and not auto_submit:
            return JsonResponse(
                {
                    "error": "El tiempo de la evaluación ha terminado."
                },
                status=403,
            )


    answers = payload.get("answers")

    if not isinstance(answers, list):
        return JsonResponse(
            {"error": "Las respuestas deben enviarse como una lista."},
            status=400,
        )

    questions = form.questions
    question_map = {q["id"]: q for q in questions}

    earned_points = 0
    total_points = 0
    reviewed_answers = []

    for answer in answers:
        if not isinstance(answer, dict):
            return JsonResponse(
                {"error": "Una respuesta tiene un formato inválido."},
                status=400,
            )

        question_id = answer.get("question")
        question = question_map.get(question_id)

        if not question:
            return JsonResponse(
                {"error": "Se recibió una pregunta no válida."},
                status=400,
            )

        value = answer.get("value")

        max_points = float(question.get("maxPoints", 1))
        total_points += max_points

        if question["type"] == "choice":
            correct = question.get("correct")
            selected = value if isinstance(value, list) else []

            is_correct = (
                correct is not None
                and len(selected) == len(correct)
                and set(selected) == set(correct)
            )

            if is_correct:
                earned_points += max_points

            reviewed_answers.append({
                "question": question_id,
                "value": value,
                "correct": is_correct,
                "earned_points": max_points if is_correct else 0,
                "max_points": max_points,
            })

        else:
            reviewed_answers.append({
                "question": question_id,
                "value": value,
                "correct": None,
                "earned_points": None,
                "max_points": max_points,
                "manual_points": None,
                "feedback": "",
                "reviewed": False,
            })

    data = {
        "answers": reviewed_answers,
        "score": {
            "earned_points": earned_points,
            "total_points": total_points,
        },
        "submitted_at": timezone.now().isoformat(),
    }

    response = FormResponse.objects.create(
        form=form,
        participation=participation,
        data=data,
    )

    participation.status = Participation.Status.SUBMITTED
    participation.save(update_fields=["status"])

    return JsonResponse({
        "saved": True,
        "response_id": response.pk,
        "score": data["score"],
    }, status=201)

@require_http_methods(["GET", "POST"])
def identify_student(request, form_id):
    try:
        form = FormRecord.objects.get(pk=form_id)
    except FormRecord.DoesNotExist:
        return JsonResponse(
            {"error": "Evaluación no encontrada."},
            status=404
        )

    if request.method == "POST":
        name = request.POST.get("student_name", "").strip()
        student_id = request.POST.get("student_id", "").strip()
        email = request.POST.get("email", "").strip().lower()

        if not name or not student_id or not email:
            return render(
                request,
                "assessments/student_identity.html",
                {
                    "form": form,
                    "error": "Todos los campos son obligatorios."
                }
            )

        try:
            participation, created = Participation.objects.get_or_create(
                form=form,
                student_id=student_id,
                defaults={
                    "student_name": name,
                    "email": email,
                }
            )
        except Exception:
            return render(
                request,
                "assessments/student_identity.html",
                {
                    "form": form,
                    "error": "No fue posible registrar la participación."
                }
            )

        # Si ya existía una participación, comprobar su identidad.
        if not created:
            if (
                    participation.student_name.strip().casefold()
                    != name.casefold()
                    or participation.email.strip().lower() != email
            ):
                return render(
                    request,
                    "assessments/student_identity.html",
                    {
                        "form": form,
                        "error": "Los datos ingresados no coinciden con los registrados."
                    }
                )

            # Si ya entregó, llevarlo directamente a sus resultados.
            if participation.status == Participation.Status.SUBMITTED:
                request.session[f"participation_{form.id}"] = participation.pk

                return redirect(
                    "assessments:student_results",
                    form_id=form.id
                )

        # Guardar la participación para responder el formulario.
        request.session[f"participation_{form.id}"] = participation.pk

        return redirect(
            f"/assessments/forms-app/#responder/{form.id}"
        )

    return render(
        request,
        "assessments/student_identity.html",
        {"form": form}
    )


@require_http_methods(["GET"])
def student_results(request, form_id):
    # Buscar la evaluación.
    try:
        form = FormRecord.objects.get(pk=form_id)
    except FormRecord.DoesNotExist:
        raise Http404("La evaluación no existe.")

    # Recuperar la participación de la sesión actual.
    participation_id = request.session.get(
        f"participation_{form.id}"
    )

    if not participation_id:
        return render(
            request,
            "assessments/student_results.html",
            {
                "error": "No tienes una sesión de estudiante válida.",
            }
        )

    try:
        participation = Participation.objects.get(
            pk=participation_id,
            form=form,
        )
    except Participation.DoesNotExist:
        return render(
            request,
            "assessments/student_results.html",
            {
                "error": "No se encontró tu participación.",
            }
        )

    # Recuperar la entrega asociada a esa participación.
    response = FormResponse.objects.filter(
        form=form,
        participation=participation,
    ).order_by("-submitted_at").first()

    if not response:
        return render(
            request,
            "assessments/student_results.html",
            {
                "error": "Todavía no existe una entrega registrada.",
            }
        )

    is_graded = (
            response.data.get("grading_status") == "graded"
    )

    results = []

    # Solo preparar las respuestas si ya fueron calificadas.
    if is_graded:
        answers_map = {
            answer.get("question"): answer
            for answer in response.data.get("answers", [])
        }

        for question in form.questions:
            answer = answers_map.get(question["id"])

            if not answer:
                continue

            value = answer.get("value")

            # Convertir los índices de las opciones en sus textos.
            if question["type"] == "choice":
                selected = value if isinstance(value, list) else []

                display_value = ", ".join(
                    question.get("options", [])[index]
                    for index in selected
                    if isinstance(index, int)
                    and 0 <= index < len(question.get("options", []))
                )

            # Mostrar el código entregado.
            elif question["type"] == "code":
                display_value = (
                    value.get("code", "")
                    if isinstance(value, dict)
                    else str(value or "")
                )

            # Respuestas abiertas.
            else:
                display_value = str(value or "")

            results.append({
                "question_text": question.get("text", ""),
                "question_type": question.get("type", ""),
                "display_value": display_value,
                "correct": answer.get("correct"),
                "earned_points": answer.get("earned_points"),
                "max_points": answer.get("max_points", 0),
                "feedback": answer.get("feedback", ""),
            })

    score = response.data.get("score", {})

    return render(
        request,
        "assessments/student_results.html",
        {
            "form": form,
            "participation": participation,
            "response": response,
            "is_graded": is_graded,
            "results": results,
            "score": score,
        }
    )
