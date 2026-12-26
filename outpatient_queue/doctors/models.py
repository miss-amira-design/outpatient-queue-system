"""Models for departments, doctors, weekly schedules, and concrete time slots."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(
        max_length=5,
        unique=True,
        help_text="Short prefix used on queue tickets, e.g. CAR, PED, GEN.",
    )
    description = models.TextField(blank=True)
    icon = models.CharField(
        max_length=60,
        default="bi-heart-pulse",
        help_text="Bootstrap Icons class name.",
    )

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self.code = self.code.upper().strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class DoctorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doctor_profile",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="doctors",
    )
    specialization = models.CharField(max_length=150)
    license_number = models.CharField(max_length=60, unique=True)
    qualifications = models.CharField(max_length=255, blank=True)
    experience_years = models.PositiveIntegerField(default=1)
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    room_number = models.CharField(max_length=30, default="OPD-101")
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to="doctors/", blank=True, null=True)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["user__first_name", "user__last_name"]

    @property
    def display_name(self):
        full = self.user.get_full_name_or_username()
        return full if full.lower().startswith("dr.") else f"Dr. {full}"

    def __str__(self):
        return f"{self.display_name} — {self.specialization}"


class DoctorSchedule(models.Model):
    """Recurring weekly clinic schedule for a doctor."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.CASCADE,
        related_name="schedules",
    )
    day_of_week = models.IntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_duration_minutes = models.PositiveIntegerField(default=20)
    max_patients_per_session = models.PositiveIntegerField(default=20)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["doctor", "day_of_week", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "day_of_week", "start_time"],
                name="unique_doctor_weekday_start",
            )
        ]

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError("End time must be after start time.")
        if self.slot_duration_minutes < 5 or self.slot_duration_minutes > 120:
            raise ValidationError("Slot duration must be between 5 and 120 minutes.")
        if self.max_patients_per_session < 1:
            raise ValidationError("Maximum patients per session must be at least 1.")

    def __str__(self):
        return (
            f"{self.doctor.display_name} | {self.get_day_of_week_display()} "
            f"{self.start_time:%H:%M}–{self.end_time:%H:%M}"
        )


class TimeSlot(models.Model):
    """Concrete bookable slot for a specific doctor and date."""

    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.CASCADE,
        related_name="time_slots",
    )
    schedule = models.ForeignKey(
        DoctorSchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_slots",
    )
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "date", "start_time"],
                name="unique_doctor_date_slot",
            )
        ]

    def __str__(self):
        status = "Available" if self.is_available else "Booked"
        return f"{self.doctor.display_name} | {self.date} {self.start_time:%H:%M} ({status})"
