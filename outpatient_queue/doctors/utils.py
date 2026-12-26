"""Utilities for generating bookable time slots from doctor schedules."""

from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import DoctorSchedule, TimeSlot


def generate_slots_for_date_range(start_date, end_date, doctor=None, schedule=None):
    """
    Generate concrete TimeSlot rows from active DoctorSchedule records.
    Respects max_patients_per_session per schedule session and avoids duplicates.
    Returns the count of newly created slots.
    """
    if end_date < start_date:
        return 0

    if schedule is not None:
        schedules = [schedule] if schedule.is_active else []
    else:
        qs = DoctorSchedule.objects.filter(is_active=True).select_related("doctor")
        if doctor is not None:
            qs = qs.filter(doctor=doctor)
        schedules = list(qs)

    created_count = 0
    current = start_date
    today = timezone.localdate()

    with transaction.atomic():
    
      while current <= end_date:
        if current >= today:
            weekday = current.weekday()
            for sched in schedules:
                if sched.day_of_week != weekday or not sched.doctor.is_available:
                    continue

                existing_for_session = TimeSlot.objects.filter(
                    doctor=sched.doctor,
                    schedule=sched,
                    date=current,
                ).count()
                remaining_capacity = max(0, sched.max_patients_per_session - existing_for_session)
                if remaining_capacity == 0:
                    continue

                cursor = datetime.combine(current, sched.start_time)
                limit = datetime.combine(current, sched.end_time)
                step = timedelta(minutes=sched.slot_duration_minutes)

                added_this_session = 0
                while cursor + step <= limit and added_this_session < remaining_capacity:
                    slot_start = cursor.time()
                    slot_end = (cursor + step).time()
                    try:
                        _, created = TimeSlot.objects.get_or_create(
                            doctor=sched.doctor,
                            date=current,
                            start_time=slot_start,
                            defaults={
                                "schedule": sched,
                                "end_time": slot_end,
                                "is_available": True,
                            },
                        )
                        if created:
                            created_count += 1
                            added_this_session += 1
                    except IntegrityError:
                        pass
                    cursor += step

        current += timedelta(days=1)

    return created_count
