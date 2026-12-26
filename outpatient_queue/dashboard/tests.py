"""Automated tests verifying authentication, RBAC, double-booking prevention, and queue numbering."""

from datetime import time, timedelta

from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import PatientProfile, User
from appointments.models import Appointment
from doctors.models import Department, DoctorProfile, TimeSlot
from queue_management.models import QueueTicket
from queue_management.services import call_next_patient, create_ticket_for_appointment


class OutpatientQueueSystemTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Cardiology", code="CAR")
        self.doctor_user = User.objects.create_user(
            username="dr_hassan",
            email="dr.hassan@example.org",
            password="StrongPassword123!",
            first_name="Hassan",
            last_name="Ali",
            role=User.Role.DOCTOR,
        )
        self.doctor = DoctorProfile.objects.create(
            user=self.doctor_user,
            department=self.dept,
            specialization="Interventional Cardiology",
            license_number="LIC-1001",
            room_number="OPD-201",
        )
        self.patient1 = User.objects.create_user(
            username="patient1",
            email="patient1@example.org",
            password="StrongPassword123!",
            first_name="Amina",
            last_name="Mohamed",
            role=User.Role.PATIENT,
        )
        PatientProfile.objects.create(user=self.patient1)

        self.patient2 = User.objects.create_user(
            username="patient2",
            email="patient2@example.org",
            password="StrongPassword123!",
            first_name="Yusuf",
            last_name="Omar",
            role=User.Role.PATIENT,
        )
        PatientProfile.objects.create(user=self.patient2)

        self.tomorrow = timezone.localdate() + timedelta(days=1)
        self.slot1 = TimeSlot.objects.create(
            doctor=self.doctor,
            date=self.tomorrow,
            start_time=time(9, 0),
            end_time=time(9, 20),
            is_available=True,
        )
        self.slot2 = TimeSlot.objects.create(
            doctor=self.doctor,
            date=self.tomorrow,
            start_time=time(9, 20),
            end_time=time(9, 40),
            is_available=True,
        )

    def test_role_based_dashboard_access(self):
        self.client.login(username="patient1", password="StrongPassword123!")
        resp_admin = self.client.get(reverse("dashboard:admin_dashboard"))
        self.assertEqual(resp_admin.status_code, 302)
        resp_doc = self.client.get(reverse("dashboard:doctor_dashboard"))
        self.assertEqual(resp_doc.status_code, 302)
        resp_pat = self.client.get(reverse("dashboard:patient_dashboard"))
        self.assertEqual(resp_pat.status_code, 200)

    def test_double_booking_prevented_by_constraint(self):
        Appointment.objects.create(
            patient=self.patient1,
            doctor=self.doctor,
            time_slot=self.slot1,
            appointment_date=self.tomorrow,
            status=Appointment.Status.WAITING,
        )
        with self.assertRaises(IntegrityError):
            Appointment.objects.create(
                patient=self.patient2,
                doctor=self.doctor,
                time_slot=self.slot1,
                appointment_date=self.tomorrow,
                status=Appointment.Status.WAITING,
            )

    def test_queue_numbering_and_call_next(self):
        a1 = Appointment.objects.create(
            patient=self.patient1,
            doctor=self.doctor,
            time_slot=self.slot1,
            appointment_date=self.tomorrow,
        )
        a2 = Appointment.objects.create(
            patient=self.patient2,
            doctor=self.doctor,
            time_slot=self.slot2,
            appointment_date=self.tomorrow,
        )
        t1 = create_ticket_for_appointment(a1)
        t2 = create_ticket_for_appointment(a2)
        self.assertEqual(t1.queue_number, 1)
        self.assertEqual(t2.queue_number, 2)
        self.assertEqual(t1.ticket_code, "CAR-001")
        self.assertEqual(t2.get_patients_ahead(), 1)

        called, prev = call_next_patient(self.doctor, target_date=self.tomorrow)
        self.assertEqual(called.pk, t1.pk)
        self.assertIsNone(prev)
        t1.refresh_from_db()
        self.assertEqual(t1.status, QueueTicket.Status.SERVING)

        called2, prev2 = call_next_patient(self.doctor, target_date=self.tomorrow)
        self.assertEqual(called2.pk, t2.pk)
        self.assertEqual(prev2.pk, t1.pk)
        t1.refresh_from_db()
        self.assertEqual(t1.status, QueueTicket.Status.COMPLETED)

    def test_live_board_api_returns_json(self):
        resp = self.client.get(reverse("queue_management:live_board_api"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("boards", data)
        self.assertEqual(len(data["boards"]), 1)
