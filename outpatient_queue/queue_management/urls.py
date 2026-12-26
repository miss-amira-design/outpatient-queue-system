from django.urls import path

from . import views

app_name = "queue_management"

urlpatterns = [
    path("live/", views.live_board_view, name="live_board"),
    path("api/live/", views.live_board_api, name="live_board_api"),
    path("ticket/<int:ticket_id>/", views.ticket_detail_view, name="ticket_detail"),
    path("api/ticket/<int:ticket_id>/", views.ticket_status_api, name="ticket_status_api"),
    path("doctor/call-next/", views.doctor_call_next_view, name="call_next"),
    path("doctor/ticket/<int:ticket_id>/<str:action>/", views.doctor_ticket_action_view, name="ticket_action"),
]
