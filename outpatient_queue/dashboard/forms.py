"""Forms for administrator system settings."""

from django import forms

from queue_management.models import SystemSettings


class SystemSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            "hospital_name",
            "hospital_tagline",
            "contact_phone",
            "contact_email",
            "hospital_address",
            "opening_hours",
            "default_slot_duration_minutes",
            "default_max_patients_per_session",
            "queue_poll_interval_seconds",
            "allow_patient_registration",
        ]
        widgets = {
            "hospital_name": forms.TextInput(attrs={"class": "form-control"}),
            "hospital_tagline": forms.TextInput(attrs={"class": "form-control"}),
            "contact_phone": forms.TextInput(attrs={"class": "form-control"}),
            "contact_email": forms.EmailInput(attrs={"class": "form-control"}),
            "hospital_address": forms.TextInput(attrs={"class": "form-control"}),
            "opening_hours": forms.TextInput(attrs={"class": "form-control"}),
            "default_slot_duration_minutes": forms.NumberInput(attrs={"class": "form-control", "min": 5, "max": 120}),
            "default_max_patients_per_session": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 200}),
            "queue_poll_interval_seconds": forms.NumberInput(attrs={"class": "form-control", "min": 3, "max": 60}),
            "allow_patient_registration": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
