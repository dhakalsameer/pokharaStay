from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.api import views

router = DefaultRouter()
router.register("hotels", views.HotelViewSet, basename="hotel")
router.register("room-types", views.RoomTypeViewSet, basename="roomtype")
router.register("rooms", views.RoomViewSet, basename="room")
router.register("bookings", views.BookingViewSet, basename="booking")
router.register("payments", views.PaymentViewSet, basename="payment")

urlpatterns = [
    path("", include(router.urls)),
]
