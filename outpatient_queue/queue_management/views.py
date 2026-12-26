"""Views for digital queue ticket, live queue board, polling JSON APIs, and doctor actions."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import doctor_required
from doctors.models import DoctorProfile

from .models import QueueTicket, SystemSettings
from .services import call_next_patient, get_doctor_queue_snapshot, set_ticket_status


@login_required
def ticket_detail_view(request, ticket_id):
    """Display digital queue ticket with live position and status polling."""
    ticket = get_object_or_404(
        QueueTicket.objects.select_related(
            "appointment",
            "appointment__patient",
            "appointment__time_slot",
            "doctor",
            "doctor__user",
            "doctor__department",
        ),
        pk=ticket_id,
    )

    is_owner = ticket.appointment.patient_id == request.user.id
    is_assigned_doctor = request.user.is_doctor and ticket.doctor.user_id == request.user.id
    if not (is_owner or is_assigned_doctor or request.user.is_admin_user):
        messages.error(request, "You do not have permission to view this queue ticket.")
        return redirect("accounts:dashboard_redirect")

    now_serving = QueueTicket.objects.filter(
        doctor=ticket.doctor,
        queue_date=ticket.queue_date,
        status=QueueTicket.Status.SERVING,
    ).first()

    return render(
        request,
        "queue/ticket_detail.html",
        {
            "ticket": ticket,
            "now_serving": now_serving,
            "position": ticket.get_queue_position(),
            "patients_ahead": ticket.get_patients_ahead(),
            "poll_interval": SystemSettings.get_settings().queue_poll_interval_seconds,
        },
    )


@login_required
@require_GET
def ticket_status_api(request, ticket_id):
    """JSON endpoint for live polling on a patient's digital queue ticket page."""
    ticket = get_object_or_404(
        QueueTicket.objects.select_related("appointment", "doctor"),
        pk=ticket_id,
    )
    is_owner = ticket.appointment.patient_id == request.user.id
    is_assigned_doctor = request.user.is_doctor and ticket.doctor.user_id == request.user.id
    if not (is_owner or is_assigned_doctor or request.user.is_admin_user):
        return JsonResponse({"error": "Forbidden"}, status=403)

    now_serving = QueueTicket.objects.filter(
        doctor=ticket.doctor,
        queue_date=ticket.queue_date,
        status=QueueTicket.Status.SERVING,
    ).first()

    return JsonResponse(
        {
            "ticket_code": ticket.ticket_code,
            "status": ticket.status,
            "status_display": ticket.get_status_display(),
            "badge_class": ticket.get_status_badge_class(),
            "position": ticket.get_queue_position(),
            "patients_ahead": ticket.get_patients_ahead(),
            "now_serving_code": now_serving.ticket_code if now_serving else "—",
            "updated_at": timezone.localtime().strftime("%I:%M:%S %p"),
        }
    )


def live_board_view(request):
    """Public live outpatient queue display board (updates automatically via JS polling)."""
    today = timezone.localdate()
    selected_doctor_id = request.GET.get("doctor", "").strip()
    doctors = DoctorProfile.objects.filter(is_available=True).select_related("user", "department")

    display_doctors = doctors
    if selected_doctor_id.isdigit():
        display_doctors = doctors.filter(pk=int(selected_doctor_id))

    boards = [get_doctor_queue_snapshot(doc, today) for doc in display_doctors]

    return render(
        request,
        "queue/live_board.html",
        {
            "boards": boards,
            "doctors": doctors,
            "selected_doctor_id": selected_doctor_id,
            "today": today,
            "poll_interval": SystemSettings.get_settings().queue_poll_interval_seconds,
        },
    )


@require_GET
def live_board_api(request):
    """JSON polling API powering the live queue board without manual page refreshes."""
    today = timezone.localdate()
    doctor_id = request.GET.get("doctor", "").strip()
    doctors = DoctorProfile.objects.filter(is_available=True).select_related("user", "department")
    if doctor_id.isdigit():
        doctors = doctors.filter(pk=int(doctor_id))

    payload = []
    for doc in doctors:
        snap = get_doctor_queue_snapshot(doc, today)
        payload.append(
            {
                "doctor_id": doc.id,
                "doctor_name": doc.display_name,
                "department": doc.department.name,
                "specialization": doc.specialization,
                "room_number": doc.room_number,
                "serving": (
                    {
                        "ticket_code": snap["serving"].ticket_code,
                        "queue_number": snap["serving"].queue_number,
                        "patient_initials": _patient_display_label(snap["serving"].appointment.patient),
                    }
                    if snap["serving"]
                    else None
                ),
                "waiting": [
                    {
                        "ticket_code": t.ticket_code,
                        "queue_number": t.queue_number,
                        "patient_initials": _patient_display_label(t.appointment.patient),
                    }
                    for t in snap["waiting"][:5]
                ],
                "waiting_count": len(snap["waiting"]),
                "completed_count": len(snap["completed"]),
                "skipped_count": len(snap["skipped"]),
            }
        )

    return JsonResponse(
        {
            "date": today.isoformat(),
            "updated_at": timezone.localtime().strftime("%I:%M:%S %p"),
            "boards": payload,
        }
    )


def _patient_display_label(user):
    """Privacy-safe abbreviated name for public lobby screens (e.g. 'Ahmed H.')."""
    first = user.first_name or user.username
    last_initial = f" {user.last_name[0].upper()}." if user.last_name else ""
    return f"{first}{last_initial}"


@doctor_required
@require_POST
def doctor_call_next_view(request):
    """Doctor action: complete current patient (if any) and call the next WAITING ticket."""
    doctor = getattr(request.user, "doctor_profile", None)
    if not doctor:
        messages.error(request, "No doctor profile is linked to this account.")
        return redirect("accounts:dashboard_redirect")

    called, previous = call_next_patient(doctor)
    if called:
        messages.success(
            request,
            f"Now calling {called.ticket_code} — {called.appointment.patient.get_full_name_or_username()}.",
        )
    elif previous:
        messages.info(request, f"Marked {previous.ticket_code} completed. No more waiting patients.")
    else:
        messages.info(request, "No patients are currently waiting in today's queue.")

    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("dashboard:doctor_dashboard")


@doctor_required
@require_POST
def doctor_ticket_action_view(request, ticket_id, action):
    """Doctor actions on an individual ticket: serve, complete, skip, or recall (waiting)."""
    doctor = getattr(request.user, "doctor_profile", None)
    ticket = get_object_or_404(QueueTicket.objects.select_related("appointment", "doctor"), pk=ticket_id)

    if not doctor or ticket.doctor_id != doctor.id:
        messages.error(request, "You can only manage patients in your own queue.")
        return redirect("dashboard:doctor_dashboard")

    action_map = {
        "serve": (QueueTicket.Status.SERVING, "is now being served."),
        "complete": (QueueTicket.Status.COMPLETED, "has been marked as completed."),
        "skip": (QueueTicket.Status.SKIPPED, "has been skipped."),
        "recall": (QueueTicket.Status.WAITING, "has been returned to the waiting queue."),
    }

    if action not in action_map:
        messages.error(request, "Invalid queue action.")
        return redirect("dashboard:doctor_dashboard")

    new_status, verb = action_map[action]
    set_ticket_status(ticket, new_status)
    messages.success(request, f"Ticket {ticket.ticket_code} {verb}")

    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("dashboard:doctor_dashboard")
