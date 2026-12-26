"""Business logic for automated queue numbering and doctor queue transitions."""

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from appointments.models import Appointment

from .models import QueueTicket


def create_ticket_for_appointment(appointment):
    """
    Create a QueueTicket with the next sequential number for (doctor, appointment_date).
    Resets automatically to 1 for each new doctor/date combination.
    Must be called inside or wrapped with transaction.atomic().
    """
    with transaction.atomic():
        max_num = (
            QueueTicket.objects.select_for_update()
            .filter(doctor=appointment.doctor, queue_date=appointment.appointment_date)
            .aggregate(max_q=Max("queue_number"))["max_q"]
        )
        next_number = (max_num or 0) + 1
        dept_code = appointment.doctor.department.code if appointment.doctor.department_id else "Q"
        ticket = QueueTicket.objects.create(
            appointment=appointment,
            doctor=appointment.doctor,
            queue_date=appointment.appointment_date,
            queue_number=next_number,
            ticket_code=f"{dept_code}-{next_number:03d}",
            status=QueueTicket.Status.WAITING,
        )
        return ticket


def cancel_ticket_for_appointment(appointment):
    """Synchronize QueueTicket status to CANCELLED when an appointment is cancelled."""
    ticket = QueueTicket.objects.filter(appointment=appointment).first()
    if ticket:
        ticket.status = QueueTicket.Status.CANCELLED
        ticket.save(update_fields=["status", "updated_at"])
    return ticket


def _sync_appointment_status(ticket, new_status):
    ticket.status = new_status
    now = timezone.now()
    if new_status == QueueTicket.Status.SERVING:
        ticket.called_at = ticket.called_at or now
        ticket.serving_started_at = now
    elif new_status == QueueTicket.Status.COMPLETED:
        ticket.completed_at = now
    ticket.save()

    appointment = ticket.appointment
    appointment.status = new_status
    appointment.save(update_fields=["status", "updated_at"])


def call_next_patient(doctor, target_date=None):
    """
    Complete any currently serving ticket for this doctor & date (if not already handled)
    and call the lowest-numbered WAITING ticket as SERVING.
    Returns (called_ticket, completed_previous_ticket).
    """
    target_date = target_date or timezone.localdate()
    with transaction.atomic():
        previous = (
            QueueTicket.objects.select_for_update()
            .filter(
                doctor=doctor,
                queue_date=target_date,
                status=QueueTicket.Status.SERVING,
            )
            .order_by("queue_number")
            .first()
        )
        if previous:
            _sync_appointment_status(previous, QueueTicket.Status.COMPLETED)

        next_ticket = (
            QueueTicket.objects.select_for_update()
            .filter(
                doctor=doctor,
                queue_date=target_date,
                status=QueueTicket.Status.WAITING,
            )
            .select_related("appointment", "appointment__patient", "doctor")
            .order_by("queue_number")
            .first()
        )
        if next_ticket:
            _sync_appointment_status(next_ticket, QueueTicket.Status.SERVING)

        return next_ticket, previous


def set_ticket_status(ticket, new_status):
    """Transition a specific queue ticket and its linked appointment atomically."""
    valid_statuses = {
        QueueTicket.Status.WAITING,
        QueueTicket.Status.SERVING,
        QueueTicket.Status.COMPLETED,
        QueueTicket.Status.SKIPPED,
        QueueTicket.Status.CANCELLED,
    }
    if new_status not in valid_statuses:
        raise ValueError(f"Invalid queue status: {new_status}")

    with transaction.atomic():
        if new_status == QueueTicket.Status.SERVING:
            # Ensure only one patient is actively SERVING for this doctor & date
            others = QueueTicket.objects.select_for_update().filter(
                doctor=ticket.doctor,
                queue_date=ticket.queue_date,
                status=QueueTicket.Status.SERVING,
            ).exclude(pk=ticket.pk)
            for other in others:
                _sync_appointment_status(other, QueueTicket.Status.WAITING)

        _sync_appointment_status(ticket, new_status)
        if new_status == QueueTicket.Status.CANCELLED:
            slot = ticket.appointment.time_slot
            if slot.date >= timezone.localdate():
                slot.is_available = True
                slot.save(update_fields=["is_available"])
    return ticket


def get_doctor_queue_snapshot(doctor, target_date=None):
    """Build a structured snapshot of a doctor's queue for dashboards and JSON polling."""
    target_date = target_date or timezone.localdate()
    tickets = (
        QueueTicket.objects.filter(doctor=doctor, queue_date=target_date)
        .select_related("appointment", "appointment__patient", "appointment__time_slot")
        .order_by("queue_number")
    )

    serving = None
    waiting = []
    completed = []
    skipped = []
    cancelled = []

    for t in tickets:
        if t.status == QueueTicket.Status.SERVING:
            serving = t
        elif t.status == QueueTicket.Status.WAITING:
            waiting.append(t)
        elif t.status == QueueTicket.Status.COMPLETED:
            completed.append(t)
        elif t.status == QueueTicket.Status.SKIPPED:
            skipped.append(t)
        elif t.status == QueueTicket.Status.CANCELLED:
            cancelled.append(t)

    return {
        "doctor": doctor,
        "date": target_date,
        "serving": serving,
        "waiting": waiting,
        "completed": completed,
        "skipped": skipped,
        "cancelled": cancelled,
        "total": tickets.count(),
    }
