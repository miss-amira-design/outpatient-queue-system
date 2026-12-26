from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    # Patient
    path("patient/", views.patient_dashboard_view, name="patient_dashboard"),
    # Doctor
    path("doctor/", views.doctor_dashboard_view, name="doctor_dashboard"),
    path("doctor/appointments/", views.doctor_appointments_view, name="doctor_appointments"),
    # Administrator
    path("admin/", views.admin_dashboard_view, name="admin_dashboard"),
    path("admin/doctors/", views.manage_doctors_view, name="manage_doctors"),
    path("admin/doctors/add/", views.doctor_create_view, name="doctor_create"),
    path("admin/doctors/<int:pk>/edit/", views.doctor_edit_view, name="doctor_edit"),
    path("admin/doctors/<int:pk>/delete/", views.doctor_delete_view, name="doctor_delete"),
    path("admin/schedules/", views.manage_schedules_view, name="manage_schedules"),
    path("admin/schedules/add/", views.schedule_create_view, name="schedule_create"),
    path("admin/schedules/<int:pk>/edit/", views.schedule_edit_view, name="schedule_edit"),
    path("admin/schedules/<int:pk>/delete/", views.schedule_delete_view, name="schedule_delete"),
    path("admin/schedules/generate/", views.generate_slots_view, name="generate_slots"),
    path("admin/patients/", views.manage_patients_view, name="manage_patients"),
    path("admin/patients/<int:pk>/toggle/", views.toggle_patient_active_view, name="toggle_patient_active"),
    path("admin/appointments/", views.manage_appointments_view, name="manage_appointments"),
    path("admin/appointments/<int:pk>/edit/", views.appointment_edit_view, name="appointment_edit"),
    path("admin/settings/", views.system_settings_view, name="settings"),
]
