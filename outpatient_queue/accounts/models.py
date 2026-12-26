"""Custom User model with role-based access control and PatientProfile."""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """Custom user supporting Patient, Doctor, and Administrator roles."""

    class Role(models.TextChoices):
        PATIENT = "PATIENT", "Patient"
        DOCTOR = "DOCTOR", "Doctor"
        ADMIN = "ADMIN", "Administrator"

    role = models.CharField(
        max_length=15,
        choices=Role.choices,
        default=Role.PATIENT,
        db_index=True,
    )
    phone = models.CharField(max_length=25, blank=True)
    email = models.EmailField(unique=True)

    REQUIRED_FIELDS = ["email", "first_name", "last_name"]

    class Meta:
        ordering = ["username"]
        verbose_name = "User"
        verbose_name_plural = "Users"

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_doctor(self):
        return self.role == self.Role.DOCTOR

    @property
    def is_admin_user(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def get_full_name_or_username(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full if full else self.username

    def __str__(self):
        return f"{self.get_full_name_or_username()} ({self.get_role_display()})"


class PatientProfile(models.Model):
    """Extended medical & demographic details for patient accounts."""

    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other / Prefer not to say"

    class BloodGroup(models.TextChoices):
        A_POS = "A+", "A+"
        A_NEG = "A-", "A-"
        B_POS = "B+", "B+"
        B_NEG = "B-", "B-"
        AB_POS = "AB+", "AB+"
        AB_NEG = "AB-", "AB-"
        O_POS = "O+", "O+"
        O_NEG = "O-", "O-"
        UNKNOWN = "UNK", "Unknown"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="patient_profile",
    )
    patient_id = models.CharField(max_length=20, unique=True, editable=False, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=Gender.choices, default=Gender.OTHER)
    blood_group = models.CharField(max_length=4, choices=BloodGroup.choices, default=BloodGroup.UNKNOWN)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=25, blank=True)
    allergies = models.TextField(blank=True, help_text="Optional known allergies or notes.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.patient_id:
            year = timezone.now().year
            prefix = f"PAT-{year}-"
            last = (
                PatientProfile.objects.filter(patient_id__startswith=prefix)
                .order_by("-patient_id")
                .first()
            )
            if last:
                try:
                    seq = int(last.patient_id.split("-")[-1]) + 1
                except ValueError:
                    seq = 1
            else:
                seq = 1
            self.patient_id = f"{prefix}{seq:04d}"
        super().save(*args, **kwargs)

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = timezone.localdate()
        return (
            today.year
            - self.date_of_birth.year
            - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))
        )

    def __str__(self):
        return f"{self.patient_id} - {self.user.get_full_name_or_username()}"
