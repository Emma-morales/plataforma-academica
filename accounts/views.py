
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required


def teacher_login(request):
    if request.user.is_authenticated:
        if request.user.role == "teacher":
            return redirect("assessments:forms_page")

        return redirect("accounts:teacher_login")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            if user.role == "teacher":
                login(request, user)
                return redirect("assessments:forms_page")

            messages.error(
                request,
                "Esta cuenta no tiene permisos de docente."
            )
        else:
            messages.error(
                request,
                "Usuario o contraseña incorrectos."
            )

    return render(request, "accounts/login.html")


@login_required
def teacher_logout(request):
    if request.method == "POST":
        logout(request)
        return redirect("accounts:teacher_login")

    return redirect("assessments:forms_page")
