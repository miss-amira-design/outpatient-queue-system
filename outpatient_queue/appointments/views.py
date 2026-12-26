"""Appointment booking, confirmation, cancellation, and AJAX slot lookup views."""

from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import patient_required
from doctors.models import DoctorProfile, TimeSlot
from queue_management.services import cancel_ticket_for_appointment, create_ticket_for_appointment

from .forms import AppointmentBookingForm
from .models import Appointment


@require_GET
def available_slots_api(request):
    """Return available dates or time slots as JSON for dynamic booking UI."""
    doctor_id = request.GET.get("doctor")
    date_str = request.GET.get("date")
    today = timezone.localdate()

    if not doctor_id or not doctor_id.isdigit():
        return JsonResponse({"dates": [], "slots": []})

    doctor = DoctorProfile.objects.filter(pk=int(doctor_id), is_available=True).first()
    if not doctor:
        return JsonResponse({"dates": [], "slots": []})

    # Always provide upcoming available dates for this doctor
    dates = list(
        TimeSlot.objects.filter(
            doctor=doctor,
            date__gte=today,
            is_available=True,
        )
        .order_by("date")
        .values_list("date", flat=True)
        .distinct()[:30]
    )
    formatted_dates = [d.isoformat() for d in dates]

    slots_data = []
    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            slots = TimeSlot.objects.filter(
                doctor=doctor,
                date=target_date,
                is_available=True,
            ).order_by("start_time")
            for s in slots:
                # Filter out past times if booking for today
                if target_date == today and s.start_time <= timezone.localtime().time():
                    continue
                slots_data.append(
                    {
                        "id": s.id,
                        "start_time": s.start_time.strftime("%H:%M"),
                        "end_time": s.end_time.strftime("%H:%M"),
                        "label": f"{s.start_time.strftime('%I:%M %p')} – {s.end_time.strftime('%I:%M %p')}",
                    }
                )
        except ValueError:
            pass

    return JsonResponse(
        {
            "doctor": doctor.display_name,
            "department": doctor.department.name,
            "room": doctor.room_number,
            "dates": formatted_dates,
            "slots": slots_data,
        }
    )


@patient_required
def book_appointment_view(request):
    """Book an outpatient appointment with strict atomic double-booking protection."""
    initial = {}
    doctor_param = request.GET.get("doctor")
    slot_param = request.GET.get("slot")

    if slot_param and slot_param.isdigit():
        slot_obj = TimeSlot.objects.filter(pk=int(slot_param), is_available=True).select_related("doctor").first()
        if slot_obj:
            initial["doctor"] = slot_obj.doctor_id
            initial["appointment_date"] = slot_obj.date
            initial["time_slot"] = slot_obj
    elif doctor_param and doctor_param.isdigit():
        initial["doctor"] = int(doctor_param)
        initial["appointment_date"] = timezone.localdate()

    if request.method == "POST":
        form = AppointmentBookingForm(request.POST)
        if form.is_valid():
            doctor = form.cleaned_data["doctor"]
            target_date = form.cleaned_data["appointment_date"]
            selected_slot = form.cleaned_data["time_slot"]
            reason = form.cleaned_data.get("reason", "").strip()

            try:
                with transaction.atomic():
                    # Lock the slot row inside the transaction to prevent concurrent bookings
                    slot = (
                        TimeSlot.objects.select_for_update()
                        .select_related("doctor")
                        .get(pk=selected_slot.pk)
                    )

                    if not slot.is_available:
                        messages.error(
                            request,
                            "Sorry, that time slot was just booked by another patient. Please select another slot.",
                        )
                        return render(request, "appointments/book_appointment.html", {"form": form})

                    if slot.date < timezone.localdate() or (
                        slot.date == timezone.localdate()
                        and slot.start_time <= timezone.localtime().time()
                    ):
                        messages.error(request, "Cannot book a time slot that has already passed.")
                        return render(request, "appointments/book_appointment.html", {"form": form})

                    # Mark slot unavailable before inserting appointment
                    slot.is_available = False
                    slot.save(update_fields=["is_available"])

                    appointment = Appointment.objects.create(
                        patient=request.user,
                        doctor=doctor,
                        time_slot=slot,
                        appointment_date=target_date,
                        status=Appointment.Status.WAITING,
                        reason=reason,
                    )

                    # Automatically assign unique queue ticket number for (doctor, date)
                    create_ticket_for_appointment(appointment)

                messages.success(
                    request,
                    f"Appointment confirmed! Reference: {appointment.reference_code}.",
                )
                return redirect("appointments:confirmation", reference_code=appointment.reference_code)

            except IntegrityError:
                messages.error(
                    request,
                    "This slot could not be booked because it is already reserved. Please choose another time slot.",
                )
        else:
            messages.error(request, "Please review the booking details below.")
    else:
        form = AppointmentBookingForm(initial=initial)

    doctors = DoctorProfile.objects.filter(is_available=True).select_related("user", "department")
    return render(
        request,
        "appointments/book_appointment.html",
        {"form": form, "doctors": doctors},
    )


@login_required
def booking_confirmation_view(request, reference_code):
    """Display confirmation summary and link to digital queue ticket."""
    appointment = get_object_or_404(
        Appointment.objects.select_related(
            "patient", "doctor", "doctor__user", "doctor__department", "time_slot", "queue_ticket"
        ),
        reference_code=reference_code,
    )
    if (
        request.user != appointment.patient
        and not request.user.is_admin_user
        and (not request.user.is_doctor or appointment.doctor.user_id != request.user.id)
    ):
        messages.error(request, "You do not have permission to view this appointment.")
        return redirect("accounts:dashboard_redirect")

    ticket = getattr(appointment, "queue_ticket", None)
    return render(
        request,
        "appointments/booking_confirmation.html",
        {"appointment": appointment, "ticket": ticket},
    )


@patient_required
def my_appointments_view(request):
    """List all upcoming and past appointments for the logged-in patient."""
    status_filter = request.GET.get("status", "").strip()
    qs = (
        Appointment.objects.filter(patient=request.user)
        .select_related("doctor", "doctor__user", "doctor__department", "time_slot", "queue_ticket")
        .order_by("-appointment_date", "-time_slot__start_time")
    )
    if status_filter and status_filter in dict(Appointment.Status.choices):
        qs = qs.filter(status=status_filter)

    return render(
        request,
        "appointments/my_appointments.html",
        {
            "appointments": qs,
            "status_filter": status_filter,
            "status_choices": Appointment.Status.choices,
        },
    )


@login_required
@require_POST
def cancel_appointment_view(request, pk):
    """Cancel an appointment and release its time slot if still upcoming."""
    appointment = get_object_or_404(
        Appointment.objects.select_related("time_slot", "doctor"),
        pk=pk,
    )

    is_owner = appointment.patient_id == request.user.id
    is_admin = request.user.is_admin_user
    if not (is_owner or is_admin):
        messages.error(request, "You do not have permission to cancel this appointment.")
        return redirect("accounts:dashboard_redirect")

    if appointment.status in (Appointment.Status.COMPLETED, Appointment.Status.CANCELLED):
        messages.warning(request, "This appointment cannot be cancelled in its current status.")
        return redirect("appointments:my_appointments" if is_owner else "dashboard:manage_appointments")

    with transaction.atomic():
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=["status", "updated_at"])

        # Release time slot back into the pool if its date is today or in the future
        slot = TimeSlot.objects.select_for_update().get(pk=appointment.time_slot_id)
        if slot.date >= timezone.localdate():
            slot.is_available = True
            slot.save(update_fields=["is_available"])

        cancel_ticket_for_appointment(appointment)

    messages.success(request, f"Appointment {appointment.reference_code} has been cancelled.")
    if is_admin and not is_owner:
        return redirect("dashboard:manage_appointments")
    return redirect("appointments:my_appointments")
