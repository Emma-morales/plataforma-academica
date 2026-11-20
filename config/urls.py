
from django.contrib import admin
from django.urls import include, path
from django.shortcuts import render

urlpatterns = [
    path("", lambda request: render(request, "home.html")),

    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("assessments/", include("assessments.urls")),
    path("submissions/", include("submissions.urls")),

    path(
        "compiler/",
        lambda request: render(request, "compiler.html"),
    ),
]
