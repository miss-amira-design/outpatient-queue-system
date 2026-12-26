"""Public doctor listing and detail views."""

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .models import Department, DoctorProfile, TimeSlot


def doctor_list_view(request):
    """Browse and filter available doctors by department or search query."""
    query = request.GET.get("q", "").strip()
    dept_id = request.GET.get("department", "").strip()
    today = timezone.localdate()

    doctors = (
        DoctorProfile.objects.filter(is_available=True)
        .select_related("user", "department")
        .annotate(
            upcoming_slots=Count(
                "time_slots",
                filter=Q(time_slots__date__gte=today, time_slots__is_available=True),
            )
        )
    )

    if query:
        doctors = doctors.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(specialization__icontains=query)
            | Q(department__name__icontains=query)
        )

    if dept_id.isdigit():
        doctors = doctors.filter(department_id=int(dept_id))

    departments = Department.objects.all()

    return render(
        request,
        "doctors/doctor_list.html",
        {
            "doctors": doctors,
            "departments": departments,
            "query": query,
            "selected_department": dept_id,
        },
    )


def doctor_detail_view(request, pk):
    """Display full doctor profile, weekly schedules, and next available slots."""
    doctor = get_object_or_404(
        DoctorProfile.objects.select_related("user", "department"),
        pk=pk,
    )
    today = timezone.localdate()
    schedules = doctor.schedules.filter(is_active=True).order_by("day_of_week", "start_time")
    upcoming_slots = (
        TimeSlot.objects.filter(
            doctor=doctor,
            date__gte=today,
            is_available=True,
        )
        .order_by("date", "start_time")[:24]
    )

    return render(
        request,
        "doctors/doctor_detail.html",
        {
            "doctor": doctor,
            "schedules": schedules,
            "upcoming_slots": upcoming_slots,
        },
    )
