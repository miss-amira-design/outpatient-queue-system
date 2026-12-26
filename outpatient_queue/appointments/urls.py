from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("book/", views.book_appointment_view, name="book"),
    path("api/slots/", views.available_slots_api, name="available_slots_api"),
    path("confirmation/<str:reference_code>/", views.booking_confirmation_view, name="confirmation"),
    path("my/", views.my_appointments_view, name="my_appointments"),
    path("<int:pk>/cancel/", views.cancel_appointment_view, name="cancel"),
]
