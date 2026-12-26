from django.contrib import admin

from .models import QueueTicket, SystemSettings


@admin.register(QueueTicket)
class QueueTicketAdmin(admin.ModelAdmin):
    list_display = ("ticket_code", "doctor", "queue_date", "queue_number", "status", "called_at", "completed_at")
    list_filter = ("status", "queue_date", "doctor__department")
    search_fields = ("ticket_code", "appointment__reference_code", "appointment__patient__last_name")
    readonly_fields = ("ticket_code", "created_at", "updated_at")


@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = ("hospital_name", "contact_phone", "contact_email", "default_slot_duration_minutes", "queue_poll_interval_seconds")
