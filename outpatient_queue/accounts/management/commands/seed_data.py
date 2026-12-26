"""Management command to populate realistic sample hospital data for testing and demos."""

from datetime import time, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import PatientProfile, User
from appointments.models import Appointment
from doctors.models import Department, DoctorProfile, DoctorSchedule, TimeSlot
from doctors.utils import generate_slots_for_date_range
from queue_management.models import QueueTicket, SystemSettings
from queue_management.services import create_ticket_for_appointment


class Command(BaseCommand):
    help = "Seed MedCare General Hospital with realistic demo accounts, schedules, slots, and live queues."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Outpatient Queue Management System...")

        # 1. System Settings
        SystemSettings.get_settings()

        # 2. Admin account
        admin_user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@medcarehospital.org",
                "first_name": "System",
                "last_name": "Administrator",
                "phone": "+252 61 500 0001",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin_user.set_password("Admin@12345")
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Created admin account: admin / Admin@12345"))

        # 3. Departments
        departments_data = [
            ("General Medicine", "GEN", "Primary outpatient consultations, checkups, and preventive care.", "bi-clipboard2-pulse"),
            ("Cardiology", "CAR", "Heart rhythm evaluation, hypertension, and cardiac follow-ups.", "bi-heart-pulse"),
            ("Pediatrics", "PED", "Comprehensive healthcare for infants, children, and adolescents.", "bi-emoji-smile"),
            ("Orthopedics", "ORT", "Bone, joint, sports injury, and mobility outpatient clinic.", "bi-bandaid"),
        ]
        departments = {}
        for name, code, desc, icon in departments_data:
            dept, _ = Department.objects.get_or_create(
                code=code,
                defaults={"name": name, "description": desc, "icon": icon},
            )
            departments[code] = dept

        # 4. Doctors
        doctors_data = [
            {
                "username": "dr_amina",
                "email": "amina.hassan@medcarehospital.org",
                "first_name": "Amina",
                "last_name": "Hassan",
                "phone": "+252 61 510 1001",
                "dept": "CAR",
                "spec": "Senior Cardiologist",
                "license": "MED-CAR-2018-01",
                "qual": "MBBS, MD (Cardiology)",
                "exp": 11,
                "fee": "35.00",
                "room": "OPD-201",
                "bio": "Specializes in preventive cardiology, echocardiography, and long-term hypertension care.",
            },
            {
                "username": "dr_omar",
                "email": "omar.abdi@medcarehospital.org",
                "first_name": "Omar",
                "last_name": "Abdi",
                "phone": "+252 61 510 1002",
                "dept": "GEN",
                "spec": "Internal Medicine Physician",
                "license": "MED-GEN-2016-02",
                "qual": "MBBS, MSc Internal Medicine",
                "exp": 13,
                "fee": "25.00",
                "room": "OPD-102",
                "bio": "Experienced outpatient physician managing diabetes, respiratory infections, and general wellness.",
            },
            {
                "username": "dr_fadumo",
                "email": "fadumo.ali@medcarehospital.org",
                "first_name": "Fadumo",
                "last_name": "Ali",
                "phone": "+252 61 510 1003",
                "dept": "PED",
                "spec": "Consultant Pediatrician",
                "license": "MED-PED-2019-03",
                "qual": "MBBS, DCH (Pediatrics)",
                "exp": 8,
                "fee": "30.00",
                "room": "OPD-105",
                "bio": "Dedicated to child development, immunizations, and acute pediatric outpatient care.",
            },
            {
                "username": "dr_ibrahim",
                "email": "ibrahim.yusuf@medcarehospital.org",
                "first_name": "Ibrahim",
                "last_name": "Yusuf",
                "phone": "+252 61 510 1004",
                "dept": "ORT",
                "spec": "Orthopedic Specialist",
                "license": "MED-ORT-2017-04",
                "qual": "MBBS, MS (Orthopedics)",
                "exp": 10,
                "fee": "40.00",
                "room": "OPD-301",
                "bio": "Focuses on fracture follow-ups, joint preservation, and musculoskeletal rehabilitation.",
            },
        ]

        doctors = []
        for d in doctors_data:
            u, u_created = User.objects.get_or_create(
                username=d["username"],
                defaults={
                    "email": d["email"],
                    "first_name": d["first_name"],
                    "last_name": d["last_name"],
                    "phone": d["phone"],
                    "role": User.Role.DOCTOR,
                },
            )
            if u_created:
                u.set_password("Doctor@12345")
                u.save()

            profile, _ = DoctorProfile.objects.get_or_create(
                user=u,
                defaults={
                    "department": departments[d["dept"]],
                    "specialization": d["spec"],
                    "license_number": d["license"],
                    "qualifications": d["qual"],
                    "experience_years": d["exp"],
                    "consultation_fee": d["fee"],
                    "room_number": d["room"],
                    "bio": d["bio"],
                    "is_available": True,
                },
            )
            doctors.append(profile)

        # 5. Schedules (Saturday-Thursday + all week coverage for easy demo testing)
        for doc in doctors:
            for weekday in range(0, 7):
                DoctorSchedule.objects.get_or_create(
                    doctor=doc,
                    day_of_week=weekday,
                    start_time=time(8, 30),
                    defaults={
                        "end_time": time(12, 30),
                        "slot_duration_minutes": 20,
                        "max_patients_per_session": 12,
                        "is_active": True,
                    },
                )
                DoctorSchedule.objects.get_or_create(
                    doctor=doc,
                    day_of_week=weekday,
                    start_time=time(14, 0),
                    defaults={
                        "end_time": time(17, 0),
                        "slot_duration_minutes": 20,
                        "max_patients_per_session": 9,
                        "is_active": True,
                    },
                )

        # 6. Generate Time Slots for next 14 days
        today = timezone.localdate()
        created_slots = generate_slots_for_date_range(today, today + timedelta(days=14))
        self.stdout.write(f"Generated {created_slots} available time slots.")

        # 7. Sample Patients
        patients_data = [
            ("patient_halima", "Halima", "Warsame", "halima.demo@example.org", "F", "O+"),
            ("patient_yusuf", "Yusuf", "Ahmed", "yusuf.demo@example.org", "M", "A+"),
            ("patient_maryam", "Maryam", "Nur", "maryam.demo@example.org", "F", "B+"),
            ("patient_abdullahi", "Abdullahi", "Farah", "abdullahi.demo@example.org", "M", "AB+"),
            ("patient_sahra", "Sahra", "Ismail", "sahra.demo@example.org", "F", "O-"),
            ("patient_khalid", "Khalid", "Hussein", "khalid.demo@example.org", "M", "A-"),
        ]
        patients = []
        for username, fname, lname, email, gender, bg in patients_data:
            u, u_created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": fname,
                    "last_name": lname,
                    "phone": "+252 61 520 2000",
                    "role": User.Role.PATIENT,
                },
            )
            if u_created:
                u.set_password("Patient@12345")
                u.save()
            PatientProfile.objects.get_or_create(
                user=u,
                defaults={"gender": gender, "blood_group": bg, "address": "Warta Nabada, Mogadishu"},
            )
            patients.append(u)

        # 8. Seed sample today appointments & live queue tickets (only if none exist today)
        if not Appointment.objects.filter(appointment_date=today).exists():
            reasons = [
                "Follow-up blood pressure check",
                "Routine consultation and checkup",
                "Persistent headache and fatigue",
                "Seasonal allergy review",
                "Lab results review",
            ]
            for idx, doc in enumerate(doctors[:2]):
                slots = list(
                    TimeSlot.objects.filter(doctor=doc, date=today, is_available=True).order_by("start_time")[:3]
                )
                for s_idx, slot in enumerate(slots):
                    pat = patients[(idx * 3 + s_idx) % len(patients)]
                    slot.is_available = False
                    slot.save(update_fields=["is_available"])
                    appt = Appointment.objects.create(
                        patient=pat,
                        doctor=doc,
                        time_slot=slot,
                        appointment_date=today,
                        status=Appointment.Status.SERVING if s_idx == 0 else Appointment.Status.WAITING,
                        reason=reasons[(idx + s_idx) % len(reasons)],
                    )
                    ticket = create_ticket_for_appointment(appt)
                    if s_idx == 0:
                        ticket.status = QueueTicket.Status.SERVING
                        ticket.called_at = timezone.now()
                        ticket.serving_started_at = timezone.now()
                        ticket.save(update_fields=["status", "called_at", "serving_started_at"])

            self.stdout.write(self.style.SUCCESS("Seeded sample live queue appointments for today."))

        self.stdout.write(self.style.SUCCESS("\nDemo credentials:"))
        self.stdout.write("  Admin:   admin / Admin@12345")
        self.stdout.write("  Doctor:  dr_amina / Doctor@12345  (also dr_omar, dr_fadumo, dr_ibrahim)")
        self.stdout.write("  Patient: patient_halima / Patient@12345")
