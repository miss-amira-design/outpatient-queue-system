"""Context processor making hospital system settings available in all templates."""

from .models import SystemSettings


def hospital_settings(request):
    try:
        settings_obj = SystemSettings.get_settings()
    except Exception:
        # Safe fallback before initial migrations have been executed
        settings_obj = {
            "hospital_name": "MedCare General Hospital",
            "hospital_tagline": "Compassionate Outpatient Care, Powered by Smart Queues",
            "contact_phone": "+252 61 500 1234",
            "contact_email": "appointments@medcarehospital.org",
            "hospital_address": "Warta Nabada District, Mogadishu, Somalia",
            "opening_hours": "Saturday – Thursday: 08:00 AM – 06:00 PM",
            "queue_poll_interval_seconds": 5,
        }
    return {"hospital_settings": settings_obj}
