# MedCare General Hospital — Outpatient Queue Management System

A complete, functional full-stack **Outpatient Queue Management System** built with **Python**, **Django 5**, **Bootstrap 5**, **JavaScript**, and **SQLite** (ready to migrate to **PostgreSQL** via environment variables).

---

## Features Overview

### Three User Roles & Role-Based Access Control
- **Patient**: Register, log in/out, update profile & medical details, browse doctors & schedules, book open appointment slots, cancel upcoming visits, view printable digital queue tickets, track live queue position, and view appointment history.
- **Doctor**: Access dedicated dashboard with sidebar navigation, view daily schedule and waiting patients, call the next patient atomically, mark visits as serving/completed/skipped/recalled, and inspect daily appointment history.
- **Administrator**: Full control over doctor profiles (add/edit/delete/deactivate), doctor schedules & bulk slot generation (with `max_patients_per_session`), patient accounts (search/activate/deactivate), all appointments, live queue monitoring, daily statistics, and hospital system settings.

### Double-Booking Prevention
Two patients can **never** reserve the same doctor's appointment slot:
1. `TimeSlot` enforces `UniqueConstraint(fields=["doctor", "date", "start_time"])`.
2. `Appointment` enforces a partial `UniqueConstraint(fields=["time_slot"], condition=~Q(status="CANCELLED"))`.
3. Booking executes inside `transaction.atomic()` using `select_for_update()` row locking.
4. Cancelling an upcoming appointment automatically releases its `TimeSlot` back into the available pool.

### Automated Digital Queue Management
- Sequential queue numbers automatically reset per **(doctor, date)** (e.g., `CAR-001`, `GEN-001`).
- Supported statuses: `WAITING`, `SERVING`, `COMPLETED`, `SKIPPED`, `CANCELLED`.
- Live Queue Board (`/queue/live/`) and Digital Ticket pages auto-refresh via JavaScript polling (`setInterval`) against JSON APIs without requiring a manual page reload.
- Public lobby screens display privacy-safe abbreviated names (e.g., `Halima W.`).

---

## Project Structure

```
outpatient_queue/
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── outpatient_queue/        # Core project settings, root URLs, WSGI/ASGI
├── accounts/                # Custom User (PATIENT/DOCTOR/ADMIN), PatientProfile, auth views, seed_data command
├── doctors/                 # Department, DoctorProfile, DoctorSchedule, TimeSlot, slot generator
├── appointments/            # Appointment model, atomic booking, AJAX slots API, confirmation, cancellation
├── queue_management/        # QueueTicket, SystemSettings, queue service logic, live board & polling APIs
├── dashboard/               # Patient, Doctor, and Administrator dashboards & tests
├── templates/               # All 19+ responsive Bootstrap 5 HTML templates
├── static/                  # Custom CSS, JS (booking & live polling), and hospital SVG logo
└── media/                   # Uploaded doctor photos
```

---

## Installation & Setup (Visual Studio Code)

### 1. Open the Project & Create a Virtual Environment
```bash
cd outpatient_queue
python -m venv venv
```

Activate the virtual environment:
- **Windows (PowerShell)**: `venv\Scripts\Activate.ps1`
- **Windows (CMD)**: `venv\Scripts\activate.bat`
- **macOS / Linux**: `source venv/bin/activate`

### 2. Install Required Packages
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables (Optional for Dev)
Copy `.env.example` to `.env`:
- **Windows**: `copy .env.example .env`
- **macOS / Linux**: `cp .env.example .env`

By default, SQLite (`db.sqlite3`) is used automatically.

### 4. Create & Apply Database Migrations
```bash
python manage.py makemigrations accounts doctors appointments queue_management
python manage.py migrate
```

### 5. Load Realistic Sample Data (Recommended for Demo)
```bash
python manage.py seed_data
```
This creates:
- **System settings** for MedCare General Hospital
- **4 Departments** (`GEN`, `CAR`, `PED`, `ORT`)
- **4 Doctors** with weekly schedules and generated slots for the next 14 days
- **6 Sample Patient accounts**
- **Sample active appointments & live queue tickets** for today

#### Demo Login Credentials
| Role | Username | Password |
| :--- | :--- | :--- |
| Administrator | `admin` | `Admin@12345` |
| Doctor (Cardiology) | `dr_amina` | `Doctor@12345` |
| Doctor (General) | `dr_omar` | `Doctor@12345` |
| Doctor (Pediatrics) | `dr_fadumo` | `Doctor@12345` |
| Doctor (Orthopedics) | `dr_ibrahim` | `Doctor@12345` |
| Patient | `patient_halima` | `Patient@12345` |

### 6. Create Your Own Administrator Account (Optional)
```bash
python manage.py createsuperuser
```
Superusers automatically receive the `ADMIN` role and can access both `/dashboard/admin/` and Django's built-in admin at `/django-admin/`.

### 7. Run the Development Server
```bash
python manage.py runserver
```
Open **http://127.0.0.1:8000/** in your browser.

---

## Migrating to PostgreSQL (Production)

1. Install PostgreSQL driver inside your virtual environment:
   ```bash
   pip install "psycopg[binary]>=3.1.18"
   ```
2. Update your `.env` file:
   ```env
   USE_POSTGRES=True
   POSTGRES_DB=outpatient_queue
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=your_secure_password
   POSTGRES_HOST=127.0.0.1
   POSTGRES_PORT=5432
   ```
3. Run `python manage.py migrate` and `python manage.py createsuperuser`.

---

## Running Tests & Verification Checklist

Run the automated test suite covering role-based access control, double-booking database constraints, queue numbering & `call_next_patient`, and the live JSON API:

```bash
python manage.py test
```

### Manual Verification Flow
1. **Home & About**: Visit `/` and `/about/`, verify navigation and live counts.
2. **Patient Flow**: Register a new account at `/accounts/register/`, browse `/doctors/`, book an open slot at `/appointments/book/`, verify instant queue ticket generation, and check `/dashboard/patient/`.
3. **Double-Booking Check**: Open the booking page in a second browser/incognito tab; confirm the already-booked slot no longer appears (and cannot be posted directly).
4. **Live Queue Board**: Open `/queue/live/` in one tab.
5. **Doctor Flow**: Log in as `dr_amina` in another tab, click **Call Next Patient** on `/dashboard/doctor/`, and watch `/queue/live/` update automatically without refreshing.
6. **Cancellation Flow**: As a patient, cancel an upcoming appointment in `/appointments/my/` and confirm its slot becomes available again for booking.
7. **Admin Flow**: Log in as `admin`, test adding/editing a doctor, generating slots for a date range, toggling patient status, editing an appointment, and updating system settings.
