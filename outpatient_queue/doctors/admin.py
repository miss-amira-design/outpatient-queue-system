from django.contrib import admin

from .models import Department, DoctorProfile, DoctorSchedule, TimeSlot


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "icon")
    search_fields = ("name", "code")


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "department", "specialization", "room_number", "is_available")
    list_filter = ("department", "is_available")
    search_fields = ("user__first_name", "user__last_name", "specialization", "license_number")


@admin.register(DoctorSchedule)
class DoctorScheduleAdmin(admin.ModelAdmin):
    list_display = ("doctor", "day_of_week", "start_time", "end_time", "slot_duration_minutes", "max_patients_per_session", "is_active")
    list_filter = ("day_of_week", "is_active", "doctor__department")


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ("doctor", "date", "start_time", "end_time", "is_available")
    list_filter = ("date", "is_available", "doctor__department")
    search_fields = ("doctor__user__first_name", "doctor__user__last_name")
