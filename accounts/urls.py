
from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.teacher_login, name="teacher_login"),
    path("logout/", views.teacher_logout, name="teacher_logout"),
]
