"""Forms for managing doctors, departments, and schedules."""

from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction

from .models import Department, DoctorProfile, DoctorSchedule

User = get_user_model()


class DoctorCreateForm(forms.Form):
    """Create both a User(role=DOCTOR) and its linked DoctorProfile atomically."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )
    first_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    phone = forms.CharField(
        max_length=25,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    specialization = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    license_number = forms.CharField(
        max_length=60,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    qualifications = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    experience_years = forms.IntegerField(
        min_value=0,
        initial=3,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )
    consultation_fee = forms.DecimalField(
        min_value=0,
        max_digits=8,
        decimal_places=2,
        initial=25.00,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
    )
    room_number = forms.CharField(
        max_length=30,
        initial="OPD-101",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )
    is_available = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    photo = forms.ImageField(
        required=False,
        widget=forms.ClearableFileInput(attrs={"class": "form-control"}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("This email address is already registered.")
        return email

    def clean_license_number(self):
        lic = self.cleaned_data["license_number"].strip()
        if DoctorProfile.objects.filter(license_number=lic).exists():
            raise forms.ValidationError("A doctor with this license number already exists.")
        return lic

    @transaction.atomic
    def save(self):
        cd = self.cleaned_data
        user = User.objects.create_user(
            username=cd["username"],
            email=cd["email"],
            password=cd["password"],
            first_name=cd["first_name"],
            last_name=cd["last_name"],
            phone=cd["phone"],
            role=User.Role.DOCTOR,
        )
        return DoctorProfile.objects.create(
            user=user,
            department=cd["department"],
            specialization=cd["specialization"],
            license_number=cd["license_number"],
            qualifications=cd["qualifications"],
            experience_years=cd["experience_years"],
            consultation_fee=cd["consultation_fee"],
            room_number=cd["room_number"],
            bio=cd["bio"],
            is_available=cd["is_available"],
            photo=cd.get("photo"),
        )


class DoctorEditForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    phone = forms.CharField(
        max_length=25,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    class Meta:
        model = DoctorProfile
        fields = [
            "department",
            "specialization",
            "license_number",
            "qualifications",
            "experience_years",
            "consultation_fee",
            "room_number",
            "bio",
            "photo",
            "is_available",
        ]
        widgets = {
            "department": forms.Select(attrs={"class": "form-select"}),
            "specialization": forms.TextInput(attrs={"class": "form-control"}),
            "license_number": forms.TextInput(attrs={"class": "form-control"}),
            "qualifications": forms.TextInput(attrs={"class": "form-control"}),
            "experience_years": forms.NumberInput(attrs={"class": "form-control"}),
            "consultation_fee": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "room_number": forms.TextInput(attrs={"class": "form-control"}),
            "bio": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "photo": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "is_available": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["last_name"].initial = self.instance.user.last_name
            self.fields["email"].initial = self.instance.user.email
            self.fields["phone"].initial = self.instance.user.phone

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        qs = User.objects.filter(email=email)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("This email address is already in use.")
        return email

    @transaction.atomic
    def save(self, commit=True):
        doctor = super().save(commit=commit)
        user = doctor.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        user.phone = self.cleaned_data["phone"]
        if commit:
            user.save()
        return doctor


class DoctorScheduleForm(forms.ModelForm):
    class Meta:
        model = DoctorSchedule
        fields = [
            "doctor",
            "day_of_week",
            "start_time",
            "end_time",
            "slot_duration_minutes",
            "max_patients_per_session",
            "is_active",
        ]
        widgets = {
            "doctor": forms.Select(attrs={"class": "form-select"}),
            "day_of_week": forms.Select(attrs={"class": "form-select"}),
            "start_time": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "end_time": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "slot_duration_minutes": forms.NumberInput(attrs={"class": "form-control"}),
            "max_patients_per_session": forms.NumberInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class SlotGenerateForm(forms.Form):
    doctor = forms.ModelChoiceField(
        queryset=DoctorProfile.objects.filter(is_available=True),
        required=False,
        empty_label="All Active Doctors",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    start_date = forms.DateField(
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    end_date = forms.DateField(
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )

    def clean(self):
        cd = super().clean()
        s = cd.get("start_date")
        e = cd.get("end_date")
        if s and e and e < s:
            raise forms.ValidationError("End date cannot be earlier than start date.")
        return cd
