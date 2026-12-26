"""WSGI config for Outpatient Queue Management System."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "outpatient_queue.settings")

application = get_wsgi_application()
