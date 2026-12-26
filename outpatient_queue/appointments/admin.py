from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "patient", "doctor", "appointment_date", "status", "created_at")
    list_filter = ("status", "appointment_date", "doctor__department")
    search_fields = ("reference_code", "patient__username", "patient__first_name", "patient__last_name", "doctor__user__last_name")
    readonly_fields = ("reference_code", "created_at", "updated_at")
