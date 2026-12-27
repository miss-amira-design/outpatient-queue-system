"""Root URL configuration for Outpatient Queue Management System."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from accounts import views as account_views

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", account_views.home_view, name="home"),
    path("about/", account_views.about_view, name="about"),
    path("accounts/", include("accounts.urls")),
    path("doctors/", include("doctors.urls")),
    path("appointments/", include("appointments.urls")),
    path("queue/", include("queue_management.urls")),
    path("dashboard/", include("dashboard.urls")),
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    re_path(r"^static/(?P<path>.*)$", serve, {"document_root": settings.BASE_DIR / "static"}),
]