"""Appointment model with strict double-booking database constraints."""

import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from doctors.models import DoctorProfile, TimeSlot


def generate_reference_code():
    """Generate a unique human-readable appointment reference code."""
    date_part = timezone.localdate().strftime("%y%m%d")
    token = secrets.token_hex(3).upper()
    return f"APT-{date_part}-{token}"


class Appointment(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        SERVING = "SERVING", "Being Served"
        COMPLETED = "COMPLETED", "Completed"
        SKIPPED = "SKIPPED", "Skipped"
        CANCELLED = "CANCELLED", "Cancelled"

    reference_code = models.CharField(
        max_length=24,
        unique=True,
        editable=False,
        default=generate_reference_code,
    )
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appointments",
        limit_choices_to={"role": "PATIENT"},
    )
    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    time_slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    appointment_date = models.DateField(db_index=True)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    reason = models.TextField(blank=True, help_text="Brief reason for visit or symptoms.")
    doctor_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-appointment_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["time_slot"],
                condition=~Q(status="CANCELLED"),
                name="unique_active_appointment_per_slot",
            )
        ]

    def clean(self):
        if self.time_slot_id and self.doctor_id:
            if self.time_slot.doctor_id != self.doctor_id:
                raise ValidationError("Selected time slot does not belong to this doctor.")
        if self.time_slot_id and self.appointment_date:
            if self.time_slot.date != self.appointment_date:
                raise ValidationError("Appointment date must match the selected time slot date.")

    def save(self, *args, **kwargs):
        if not self.reference_code:
            code = generate_reference_code()
            while Appointment.objects.filter(reference_code=code).exists():
                code = generate_reference_code()
            self.reference_code = code
        if self.time_slot_id and not self.appointment_date:
            self.appointment_date = self.time_slot.date
        super().save(*args, **kwargs)

    @property
    def can_cancel(self):
        return (
            self.status == self.Status.WAITING
            and self.appointment_date >= timezone.localdate()
        )

    def get_status_badge_class(self):
        return {
            self.Status.WAITING: "bg-warning text-dark",
            self.Status.SERVING: "bg-primary",
            self.Status.COMPLETED: "bg-success",
            self.Status.SKIPPED: "bg-secondary",
            self.Status.CANCELLED: "bg-danger",
        }.get(self.status, "bg-light text-dark")

    def __str__(self):
        return f"{self.reference_code} | {self.patient.get_full_name_or_username()} → {self.doctor.display_name}"
