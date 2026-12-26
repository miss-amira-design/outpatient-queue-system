"""Models for digital queue tickets and configurable hospital settings."""

from django.db import models

from appointments.models import Appointment
from doctors.models import DoctorProfile


class QueueTicket(models.Model):
    """Queue ticket uniquely numbered per doctor and appointment date."""

    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        SERVING = "SERVING", "Being Served"
        COMPLETED = "COMPLETED", "Completed"
        SKIPPED = "SKIPPED", "Skipped"
        CANCELLED = "CANCELLED", "Cancelled"

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="queue_ticket",
    )
    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.CASCADE,
        related_name="queue_tickets",
    )
    queue_date = models.DateField(db_index=True)
    queue_number = models.PositiveIntegerField()
    ticket_code = models.CharField(max_length=20, editable=False)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    called_at = models.DateTimeField(null=True, blank=True)
    serving_started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["queue_date", "queue_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "queue_date", "queue_number"],
                name="unique_queue_number_per_doctor_date",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.ticket_code and self.doctor_id and self.queue_number:
            dept_code = self.doctor.department.code if self.doctor.department_id else "Q"
            self.ticket_code = f"{dept_code}-{self.queue_number:03d}"
        super().save(*args, **kwargs)

    def get_queue_position(self):
        """Return 1-based position ahead of this ticket among WAITING tickets for the same doctor & date."""
        if self.status != self.Status.WAITING:
            return 0
        ahead = QueueTicket.objects.filter(
            doctor=self.doctor,
            queue_date=self.queue_date,
            status=self.Status.WAITING,
            queue_number__lt=self.queue_number,
        ).count()
        serving_now = QueueTicket.objects.filter(
            doctor=self.doctor,
            queue_date=self.queue_date,
            status=self.Status.SERVING,
        ).count()
        return ahead + serving_now + 1

    def get_patients_ahead(self):
        """Return count of waiting patients ahead of this ticket."""
        if self.status != self.Status.WAITING:
            return 0
        return QueueTicket.objects.filter(
            doctor=self.doctor,
            queue_date=self.queue_date,
            status=self.Status.WAITING,
            queue_number__lt=self.queue_number,
        ).count()

    def get_status_badge_class(self):
        return {
            self.Status.WAITING: "bg-warning text-dark",
            self.Status.SERVING: "bg-primary",
            self.Status.COMPLETED: "bg-success",
            self.Status.SKIPPED: "bg-secondary",
            self.Status.CANCELLED: "bg-danger",
        }.get(self.status, "bg-light text-dark")

    def __str__(self):
        return f"{self.ticket_code} ({self.queue_date}) — {self.get_status_display()}"


class SystemSettings(models.Model):
    """Singleton configuration row editable by administrators."""

    hospital_name = models.CharField(max_length=150, default="MedCare General Hospital")
    hospital_tagline = models.CharField(
        max_length=255,
        default="Compassionate Outpatient Care, Powered by Smart Queues",
    )
    contact_phone = models.CharField(max_length=40, default="+252 61 500 1234")
    contact_email = models.EmailField(default="appointments@medcarehospital.org")
    hospital_address = models.CharField(
        max_length=255,
        default="Warta Nabada District, Mogadishu, Somalia",
    )
    opening_hours = models.CharField(
        max_length=120,
        default="Saturday – Thursday: 08:00 AM – 06:00 PM",
    )
    default_slot_duration_minutes = models.PositiveIntegerField(default=20)
    default_max_patients_per_session = models.PositiveIntegerField(default=20)
    queue_poll_interval_seconds = models.PositiveIntegerField(default=5)
    allow_patient_registration = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "System Settings"
        verbose_name_plural = "System Settings"

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return self.hospital_name
