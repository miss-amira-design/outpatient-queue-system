"""Forms for appointment booking and admin appointment updates."""

from django import forms
from django.utils import timezone

from doctors.models import DoctorProfile, TimeSlot

from .models import Appointment


class AppointmentBookingForm(forms.Form):
    doctor = forms.ModelChoiceField(
        queryset=DoctorProfile.objects.filter(is_available=True).select_related("user", "department"),
        widget=forms.Select(attrs={"class": "form-select", "id": "id_doctor"}),
    )
    appointment_date = forms.DateField(
        widget=forms.DateInput(
            attrs={"class": "form-control", "type": "date", "id": "id_appointment_date"}
        ),
    )
    time_slot = forms.ModelChoiceField(
        queryset=TimeSlot.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "id": "id_time_slot"}),
        empty_label="Select an available time slot",
    )
    reason = forms.CharField(
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Briefly describe your reason for visiting (optional).",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["appointment_date"].widget.attrs["min"] = today.isoformat()

        doctor_id = self.data.get("doctor") or self.initial.get("doctor")
        date_val = self.data.get("appointment_date") or self.initial.get("appointment_date")

        if doctor_id and date_val:
            try:
                self.fields["time_slot"].queryset = TimeSlot.objects.filter(
                    doctor_id=doctor_id,
                    date=date_val,
                    is_available=True,
                ).order_by("start_time")
            except (ValueError, TypeError):
                self.fields["time_slot"].queryset = TimeSlot.objects.none()
        elif self.initial.get("time_slot"):
            slot = self.initial["time_slot"]
            if isinstance(slot, TimeSlot):
                self.fields["time_slot"].queryset = TimeSlot.objects.filter(
                    doctor=slot.doctor,
                    date=slot.date,
                    is_available=True,
                ).order_by("start_time")

    def clean_appointment_date(self):
        d = self.cleaned_data["appointment_date"]
        if d < timezone.localdate():
            raise forms.ValidationError("You cannot book an appointment in the past.")
        return d

    def clean(self):
        cd = super().clean()
        doctor = cd.get("doctor")
        date_val = cd.get("appointment_date")
        slot = cd.get("time_slot")

        if doctor and date_val and slot:
            if slot.doctor_id != doctor.id:
                raise forms.ValidationError("The selected time slot does not belong to this doctor.")
            if slot.date != date_val:
                raise forms.ValidationError("The selected time slot does not match the chosen date.")
            if not slot.is_available:
                raise forms.ValidationError("This time slot is no longer available. Please pick another.")
        return cd


class AppointmentAdminEditForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["status", "doctor_notes", "reason"]
        widgets = {
            "status": forms.Select(attrs={"class": "form-select"}),
            "doctor_notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "reason": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }
