"""Role-based access control decorators."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def role_required(*allowed_roles):
    """Ensure the authenticated user holds one of the allowed roles."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if user.is_superuser and "ADMIN" in allowed_roles:
                return view_func(request, *args, **kwargs)
            if user.role in allowed_roles:
                return view_func(request, *args, **kwargs)
            messages.error(request, "You do not have permission to access that page.")
            return redirect("accounts:dashboard_redirect")

        return _wrapped

    return decorator


def patient_required(view_func):
    return role_required("PATIENT")(view_func)


def doctor_required(view_func):
    return role_required("DOCTOR")(view_func)


def admin_required(view_func):
    return role_required("ADMIN")(view_func)
