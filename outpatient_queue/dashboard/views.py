"""Role-based dashboard and administration views for Patient, Doctor, and Admin."""

from datetime import timedelta

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required, doctor_required, patient_required
from accounts.models import PatientProfile, User
from appointments.forms import AppointmentAdminEditForm
from appointments.models import Appointment
from doctors.forms import DoctorCreateForm, DoctorEditForm, DoctorScheduleForm, SlotGenerateForm
from doctors.models import Department, DoctorProfile, DoctorSchedule, TimeSlot
from doctors.utils import generate_slots_for_date_range
from queue_management.models import QueueTicket, SystemSettings
from queue_management.services import get_doctor_queue_snapshot, set_ticket_status

from .forms import SystemSettingsForm


# ==========================
# PATIENT DASHBOARD
# ==========================
@patient_required
def patient_dashboard_view(request):
    today = timezone.localdate()
    user = request.user
    patient_profile, _ = PatientProfile.objects.get_or_create(user=user)

    upcoming_appointments = (
        Appointment.objects.filter(
            patient=user,
            appointment_date__gte=today,
            status__in=[Appointment.Status.WAITING, Appointment.Status.SERVING],
        )
        .select_related("doctor", "doctor__user", "doctor__department", "time_slot", "queue_ticket")
        .order_by("appointment_date", "time_slot__start_time")
    )

    active_appointment = upcoming_appointments.filter(appointment_date=today).first() or upcoming_appointments.first()
    active_ticket = getattr(active_appointment, "queue_ticket", None) if active_appointment else None

    history = (
        Appointment.objects.filter(patient=user)
        .select_related("doctor", "doctor__user", "doctor__department", "time_slot", "queue_ticket")
        .order_by("-appointment_date", "-time_slot__start_time")[:8]
    )

    counts = Appointment.objects.filter(patient=user).aggregate(
        total=Count("id"),
        waiting=Count("id", filter=Q(status=Appointment.Status.WAITING)),
        completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
        cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
    )

    return render(
        request,
        "dashboard/patient_dashboard.html",
        {
            "patient_profile": patient_profile,
            "upcoming_appointments": upcoming_appointments[:5],
            "active_ticket": active_ticket,
            "active_position": active_ticket.get_queue_position() if active_ticket else 0,
            "history": history,
            "counts": counts,
        },
    )


# ==========================
# DOCTOR DASHBOARD & APPOINTMENTS
# ==========================
@doctor_required
def doctor_dashboard_view(request):
    today = timezone.localdate()
    doctor = getattr(request.user, "doctor_profile", None)
    if not doctor:
        messages.error(request, "No doctor profile is linked to your account. Contact an administrator.")
        return redirect("home")

    snapshot = get_doctor_queue_snapshot(doctor, today)
    all_today_tickets = (
        QueueTicket.objects.filter(doctor=doctor, queue_date=today)
        .select_related("appointment", "appointment__patient", "appointment__time_slot")
        .order_by("queue_number")
    )

    stats = {
        "total_today": snapshot["total"],
        "waiting": len(snapshot["waiting"]),
        "completed": len(snapshot["completed"]),
        "skipped": len(snapshot["skipped"]),
        "cancelled": len(snapshot["cancelled"]),
    }

    return render(
        request,
        "dashboard/doctor_dashboard.html",
        {
            "doctor": doctor,
            "today": today,
            "serving": snapshot["serving"],
            "waiting_tickets": snapshot["waiting"],
            "all_today_tickets": all_today_tickets,
            "stats": stats,
        },
    )


@doctor_required
def doctor_appointments_view(request):
    doctor = getattr(request.user, "doctor_profile", None)
    if not doctor:
        messages.error(request, "No doctor profile is linked to your account.")
        return redirect("home")

    date_filter = request.GET.get("date", timezone.localdate().isoformat()).strip()
    status_filter = request.GET.get("status", "").strip()

    qs = (
        Appointment.objects.filter(doctor=doctor)
        .select_related("patient", "time_slot", "queue_ticket")
        .order_by("-appointment_date", "time_slot__start_time")
    )
    if date_filter:
        qs = qs.filter(appointment_date=date_filter)
    if status_filter and status_filter in dict(Appointment.Status.choices):
        qs = qs.filter(status=status_filter)

    return render(
        request,
        "dashboard/doctor_appointments.html",
        {
            "doctor": doctor,
            "appointments": qs,
            "date_filter": date_filter,
            "status_filter": status_filter,
            "status_choices": Appointment.Status.choices,
        },
    )


# ==========================
# ADMINISTRATOR DASHBOARD
# ==========================
@admin_required
def admin_dashboard_view(request):
    today = timezone.localdate()

    stats = {
        "total_patients": User.objects.filter(role=User.Role.PATIENT).count(),
        "total_doctors": DoctorProfile.objects.count(),
        "active_doctors": DoctorProfile.objects.filter(is_available=True).count(),
        "today_appointments": Appointment.objects.filter(appointment_date=today).count(),
        "waiting_today": Appointment.objects.filter(
            appointment_date=today, status=Appointment.Status.WAITING
        ).count(),
        "serving_today": Appointment.objects.filter(
            appointment_date=today, status=Appointment.Status.SERVING
        ).count(),
        "completed_today": Appointment.objects.filter(
            appointment_date=today, status=Appointment.Status.COMPLETED
        ).count(),
        "cancelled_today": Appointment.objects.filter(
            appointment_date=today, status=Appointment.Status.CANCELLED
        ).count(),
        "total_appointments": Appointment.objects.count(),
    }

    department_stats = Department.objects.annotate(
        doctor_count=Count("doctors", distinct=True),
        appointment_count=Count("doctors__appointments", distinct=True),
    ).order_by("-appointment_count")

    recent_bookings = (
        Appointment.objects.select_related(
            "patient", "doctor", "doctor__user", "doctor__department", "time_slot", "queue_ticket"
        )
        .order_by("-created_at")[:10]
    )

    today_queues = [
        get_doctor_queue_snapshot(doc, today)
        for doc in DoctorProfile.objects.filter(is_available=True).select_related("user", "department")[:6]
    ]

    return render(
        request,
        "dashboard/admin_dashboard.html",
        {
            "today": today,
            "stats": stats,
            "department_stats": department_stats,
            "recent_bookings": recent_bookings,
            "today_queues": today_queues,
        },
    )


# ==========================
# ADMIN: DOCTOR MANAGEMENT
# ==========================
@admin_required
def manage_doctors_view(request):
    query = request.GET.get("q", "").strip()
    doctors = DoctorProfile.objects.select_related("user", "department").annotate(
        schedule_count=Count("schedules", distinct=True),
        appointment_count=Count("appointments", distinct=True),
    )
    if query:
        doctors = doctors.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(specialization__icontains=query)
            | Q(department__name__icontains=query)
        )
    return render(
        request,
        "dashboard/manage_doctors.html",
        {"doctors": doctors, "query": query},
    )


@admin_required
def doctor_create_view(request):
    if request.method == "POST":
        form = DoctorCreateForm(request.POST, request.FILES)
        if form.is_valid():
            doctor = form.save()
            messages.success(request, f"{doctor.display_name} has been added successfully.")
            return redirect("dashboard:manage_doctors")
        messages.error(request, "Please correct the errors below.")
    else:
        form = DoctorCreateForm()
    return render(
        request,
        "dashboard/doctor_form.html",
        {"form": form, "title": "Add New Doctor", "is_edit": False},
    )


@admin_required
def doctor_edit_view(request, pk):
    doctor = get_object_or_404(DoctorProfile.objects.select_related("user"), pk=pk)
    if request.method == "POST":
        form = DoctorEditForm(request.POST, request.FILES, instance=doctor)
        if form.is_valid():
            form.save()
            messages.success(request, f"{doctor.display_name} has been updated.")
            return redirect("dashboard:manage_doctors")
        messages.error(request, "Please check the highlighted fields.")
    else:
        form = DoctorEditForm(instance=doctor)
    return render(
        request,
        "dashboard/doctor_form.html",
        {"form": form, "title": f"Edit {doctor.display_name}", "is_edit": True, "doctor": doctor},
    )


@admin_required
@require_POST
def doctor_delete_view(request, pk):
    doctor = get_object_or_404(DoctorProfile.objects.select_related("user"), pk=pk)
    if doctor.appointments.exclude(status=Appointment.Status.CANCELLED).exists():
        doctor.is_available = False
        doctor.save(update_fields=["is_available"])
        messages.warning(
            request,
            f"{doctor.display_name} has existing appointments and was marked unavailable instead of deleted.",
        )
    else:
        user = doctor.user
        name = doctor.display_name
        doctor.delete()
        user.delete()
        messages.success(request, f"{name} has been removed from the system.")
    return redirect("dashboard:manage_doctors")


# ==========================
# ADMIN: SCHEDULE & SLOT MANAGEMENT
# ==========================
@admin_required
def manage_schedules_view(request):
    today = timezone.localdate()
    schedules = DoctorSchedule.objects.select_related("doctor", "doctor__user", "doctor__department").order_by(
        "doctor__user__first_name", "day_of_week", "start_time"
    )
    upcoming_slot_count = TimeSlot.objects.filter(date__gte=today, is_available=True).count()
    gen_form = SlotGenerateForm(
        initial={"start_date": today, "end_date": today + timedelta(days=14)}
    )
    return render(
        request,
        "dashboard/manage_schedules.html",
        {
            "schedules": schedules,
            "upcoming_slot_count": upcoming_slot_count,
            "gen_form": gen_form,
        },
    )


@admin_required
def schedule_create_view(request):
    if request.method == "POST":
        form = DoctorScheduleForm(request.POST)
        if form.is_valid():
            sched = form.save()
            today = timezone.localdate()
            created = generate_slots_for_date_range(today, today + timedelta(days=14), schedule=sched)
            messages.success(
                request,
                f"Schedule saved for {sched.doctor.display_name}. Generated {created} time slots for the next 14 days.",
            )
            return redirect("dashboard:manage_schedules")
        messages.error(request, "Please check the schedule details.")
    else:
        form = DoctorScheduleForm()
    return render(
        request,
        "dashboard/schedule_form.html",
        {"form": form, "title": "Add Doctor Schedule"},
    )


@admin_required
def schedule_edit_view(request, pk):
    schedule = get_object_or_404(DoctorSchedule, pk=pk)
    if request.method == "POST":
        form = DoctorScheduleForm(request.POST, instance=schedule)
        if form.is_valid():
            sched = form.save()
            messages.success(request, f"Schedule updated for {sched.doctor.display_name}.")
            return redirect("dashboard:manage_schedules")
    else:
        form = DoctorScheduleForm(instance=schedule)
    return render(
        request,
        "dashboard/schedule_form.html",
        {"form": form, "title": "Edit Doctor Schedule"},
    )


@admin_required
@require_POST
def schedule_delete_view(request, pk):
    schedule = get_object_or_404(DoctorSchedule, pk=pk)
    schedule.delete()
    messages.success(request, "Schedule deleted successfully.")
    return redirect("dashboard:manage_schedules")


@admin_required
@require_POST
def generate_slots_view(request):
    form = SlotGenerateForm(request.POST)
    if form.is_valid():
        created = generate_slots_for_date_range(
            start_date=form.cleaned_data["start_date"],
            end_date=form.cleaned_data["end_date"],
            doctor=form.cleaned_data.get("doctor"),
        )
        messages.success(request, f"Successfully generated {created} new available appointment slots.")
    else:
        messages.error(request, "Could not generate slots. Please check the selected date range.")
    return redirect("dashboard:manage_schedules")


# ==========================
# ADMIN: PATIENT MANAGEMENT
# ==========================
@admin_required
def manage_patients_view(request):
    query = request.GET.get("q", "").strip()
    patients = (
        User.objects.filter(role=User.Role.PATIENT)
        .select_related("patient_profile")
        .annotate(appointment_count=Count("appointments"))
        .order_by("-date_joined")
    )
    if query:
        patients = patients.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(patient_profile__patient_id__icontains=query)
        )
    return render(
        request,
        "dashboard/manage_patients.html",
        {"patients": patients, "query": query},
    )


@admin_required
@require_POST
def toggle_patient_active_view(request, pk):
    patient = get_object_or_404(User, pk=pk, role=User.Role.PATIENT)
    patient.is_active = not patient.is_active
    patient.save(update_fields=["is_active"])
    state = "activated" if patient.is_active else "deactivated"
    messages.success(request, f"Patient account {patient.username} has been {state}.")
    return redirect("dashboard:manage_patients")


# ==========================
# ADMIN: APPOINTMENT MANAGEMENT
# ==========================
@admin_required
def manage_appointments_view(request):
    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    date_filter = request.GET.get("date", "").strip()

    qs = Appointment.objects.select_related(
        "patient", "doctor", "doctor__user", "doctor__department", "time_slot", "queue_ticket"
    ).order_by("-appointment_date", "-created_at")

    if query:
        qs = qs.filter(
            Q(reference_code__icontains=query)
            | Q(patient__first_name__icontains=query)
            | Q(patient__last_name__icontains=query)
            | Q(doctor__user__first_name__icontains=query)
            | Q(doctor__user__last_name__icontains=query)
        )
    if status_filter and status_filter in dict(Appointment.Status.choices):
        qs = qs.filter(status=status_filter)
    if date_filter:
        qs = qs.filter(appointment_date=date_filter)

    return render(
        request,
        "dashboard/manage_appointments.html",
        {
            "appointments": qs[:100],
            "query": query,
            "status_filter": status_filter,
            "date_filter": date_filter,
            "status_choices": Appointment.Status.choices,
        },
    )


@admin_required
def appointment_edit_view(request, pk):
    appointment = get_object_or_404(
        Appointment.objects.select_related("patient", "doctor", "time_slot", "queue_ticket"),
        pk=pk,
    )
    if request.method == "POST":
        form = AppointmentAdminEditForm(request.POST, instance=appointment)
        if form.is_valid():
            appt = form.save()
            ticket = getattr(appt, "queue_ticket", None)
            if ticket:
                set_ticket_status(ticket, appt.status)
            elif appt.status == Appointment.Status.CANCELLED and appt.time_slot.date >= timezone.localdate():
                appt.time_slot.is_available = True
                appt.time_slot.save(update_fields=["is_available"])
            messages.success(request, f"Appointment {appt.reference_code} updated.")
            return redirect("dashboard:manage_appointments")
    else:
        form = AppointmentAdminEditForm(instance=appointment)
    return render(
        request,
        "dashboard/appointment_edit.html",
        {"form": form, "appointment": appointment},
    )


# ==========================
# ADMIN: SYSTEM SETTINGS
# ==========================
@admin_required
def system_settings_view(request):
    settings_obj = SystemSettings.get_settings()
    if request.method == "POST":
        form = SystemSettingsForm(request.POST, instance=settings_obj)
        if form.is_valid():
            form.save()
            messages.success(request, "System settings updated successfully.")
            return redirect("dashboard:settings")
    else:
        form = SystemSettingsForm(instance=settings_obj)
    return render(
        request,
        "dashboard/settings.html",
        {"form": form, "settings_obj": settings_obj},
    )
