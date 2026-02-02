"""URL configuration for scnr project."""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include

from app.api.views import health_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_view),
    path("api/", include("app.api.urls")),
    path(
        "sign-in/",
        auth_views.LoginView.as_view(
            template_name="sign-in-basic.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("sign-out/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("app.urls")),
]
