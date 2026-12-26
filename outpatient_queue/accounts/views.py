"""Views for public pages, authentication, profile updates, and role redirection."""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from appointments.models import Appointment
from doctors.models import Department, DoctorProfile
from queue_management.models import QueueTicket

from .forms import LoginForm, PatientProfileForm, PatientRegistrationForm, UserBasicUpdateForm
from .models import PatientProfile, User


def home_view(request):
    """Public landing page with hospital overview, services, doctors preview, and queue stats."""
    today = timezone.localdate()
    departments = Department.objects.all()[:6]
    featured_doctors = (
        DoctorProfile.objects.filter(is_available=True)
        .select_related("user", "department")[:4]
    )
    stats = {
        "doctors_count": DoctorProfile.objects.filter(is_available=True).count(),
        "departments_count": Department.objects.count(),
        "today_appointments": Appointment.objects.filter(appointment_date=today).exclude(
            status=Appointment.Status.CANCELLED
        ).count(),
        "active_queues": QueueTicket.objects.filter(
            queue_date=today,
            status__in=[QueueTicket.Status.WAITING, QueueTicket.Status.SERVING],
        ).count(),
    }
    return render(
        request,
        "pages/home.html",
        {
            "departments": departments,
            "featured_doctors": featured_doctors,
            "stats": stats,
        },
    )


def about_view(request):
    """About the hospital page."""
    departments = Department.objects.all()
    doctor_count = DoctorProfile.objects.filter(is_available=True).count()
    return render(
        request,
        "pages/about.html",
        {
            "departments": departments,
            "doctor_count": doctor_count,
        },
    )


def register_view(request):
    """Patient self-registration page."""
    if request.user.is_authenticated:
        return redirect("accounts:dashboard_redirect")

    if request.method == "POST":
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome, {user.first_name}! Your patient account has been created.",
            )
            return redirect("dashboard:patient_dashboard")
        messages.error(request, "Please correct the errors below.")
    else:
        form = PatientRegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    """Unified login view routing users to their role dashboard."""
    if request.user.is_authenticated:
        return redirect("accounts:dashboard_redirect")

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name_or_username()}!")
            next_url = request.GET.get("next") or request.POST.get("next")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect("accounts:dashboard_redirect")
        messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = LoginForm(request)

    return render(request, "accounts/login.html", {"form": form})


@login_required
def logout_view(request):
    """Log out user safely via POST (also handles graceful GET fallback)."""
    logout(request)
    messages.info(request, "You have been logged out securely.")
    return redirect("home")


@login_required
def dashboard_redirect_view(request):
    """Redirect authenticated users to their role-specific dashboard."""
    user = request.user
    if user.is_admin_user:
        return redirect("dashboard:admin_dashboard")
    if user.is_doctor:
        return redirect("dashboard:doctor_dashboard")
    return redirect("dashboard:patient_dashboard")


@login_required
def profile_view(request):
    """View and update user profile details."""
    user = request.user
    patient_profile = None
    if user.is_patient:
        patient_profile, _ = PatientProfile.objects.get_or_create(user=user)

    if request.method == "POST":
        user_form = UserBasicUpdateForm(request.POST, instance=user)
        profile_form = (
            PatientProfileForm(request.POST, instance=patient_profile)
            if patient_profile
            else None
        )
        valid_user = user_form.is_valid()
        valid_profile = profile_form.is_valid() if profile_form else True

        if valid_user and valid_profile:
            user_form.save()
            if profile_form:
                profile_form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
        messages.error(request, "Please check the highlighted fields.")
    else:
        user_form = UserBasicUpdateForm(instance=user)
        profile_form = PatientProfileForm(instance=patient_profile) if patient_profile else None

    return render(
        request,
        "accounts/profile.html",
        {
            "user_form": user_form,
            "profile_form": profile_form,
            "patient_profile": patient_profile,
        },
    )
