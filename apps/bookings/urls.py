from django.urls import path

from apps.bookings import views

app_name = "bookings"

urlpatterns = [
    path("search/", views.search_rooms, name="search"),
    path("rooms/<int:room_pk>/book/", views.create_booking, name="create"),
    path("", views.BookingListView.as_view(), name="list"),
    path("<int:pk>/", views.BookingDetailView.as_view(), name="detail"),
    path("<int:pk>/cancel/", views.cancel_booking, name="cancel"),
    path("<int:pk>/confirmation/", views.booking_confirmation, name="confirmation"),
]
