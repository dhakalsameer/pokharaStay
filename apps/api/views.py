from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import managed_hotels
from apps.bookings.models import Booking
from apps.bookings.services import cancel_booking, get_available_rooms
from apps.payments.models import Payment
from apps.properties.models import Hotel, Room, RoomType

from .filters import BookingFilter, HotelFilter, PaymentFilter, RoomFilter, RoomTypeFilter
from .permissions import CanManageBooking, IsAdminOrOwnerOrReadOnly, IsPropertyStaffOrReadOnly
from .serializers import (
    AvailabilityQuerySerializer,
    BookingSerializer,
    HotelSerializer,
    PaymentSerializer,
    RoomSerializer,
    RoomTypeSerializer,
)


class HotelViewSet(viewsets.ModelViewSet):
    serializer_class = HotelSerializer
    lookup_value_regex = r"\d+"
    permission_classes = [IsAuthenticated, IsAdminOrOwnerOrReadOnly]
    filterset_class = HotelFilter
    search_fields = ("name", "address", "city")
    ordering_fields = ("name", "created_at")
    ordering = ("name",)

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_property_user:
            return managed_hotels(user).select_related("owner").prefetch_related("room_types")
        return Hotel.objects.filter(is_active=True).select_related("owner").prefetch_related("room_types")

    def perform_create(self, serializer):
        if self.request.user.is_owner:
            serializer.save(owner=self.request.user)
        else:
            serializer.save()


class RoomTypeViewSet(viewsets.ModelViewSet):
    serializer_class = RoomTypeSerializer
    lookup_value_regex = r"\d+"
    permission_classes = [IsAuthenticated, IsAdminOrOwnerOrReadOnly]
    filterset_class = RoomTypeFilter
    search_fields = ("name", "description")
    ordering_fields = ("base_price", "name")

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_property_user:
            return RoomType.objects.filter(hotel__in=managed_hotels(user)).select_related("hotel")
        return RoomType.objects.filter(hotel__is_active=True).select_related("hotel")

    def perform_create(self, serializer):
        if not serializer.validated_data.get("hotel") and self.request.user.is_owner:
            hotel = managed_hotels(self.request.user).first()
            serializer.save(hotel=hotel)
        else:
            serializer.save()


class RoomViewSet(viewsets.ModelViewSet):
    serializer_class = RoomSerializer
    lookup_value_regex = r"\d+"
    permission_classes = [IsAuthenticated, IsAdminOrOwnerOrReadOnly]
    filterset_class = RoomFilter
    search_fields = ("room_number", "hotel__name", "room_type__name")
    ordering_fields = ("room_number", "created_at")
    ordering = ("room_number",)

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_property_user:
            return Room.objects.filter(hotel__in=managed_hotels(user)).select_related("hotel", "room_type")
        return Room.objects.filter(is_active=True, hotel__is_active=True).select_related("hotel", "room_type")

    @action(detail=False, methods=["get"], url_path="available")
    def available(self, request):
        query = AvailabilityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        try:
            rooms = get_available_rooms(
                data["check_in"],
                data["check_out"],
                hotel=data.get("hotel"),
                city=data.get("city"),
                hotel_name=data.get("name"),
                guests=data.get("guests", 1),
            )
        except DjangoValidationError as error:
            return Response({"detail": error.messages}, status=status.HTTP_400_BAD_REQUEST)
        page = self.paginate_queryset(rooms)
        if page is not None:
            return self.get_paginated_response(RoomSerializer(page, many=True).data)
        return Response(RoomSerializer(rooms, many=True).data)


class BookingViewSet(viewsets.ModelViewSet):
    serializer_class = BookingSerializer
    queryset = Booking.objects.none()
    lookup_value_regex = r"\d+"
    permission_classes = [IsAuthenticated, CanManageBooking]
    filterset_class = BookingFilter
    search_fields = ("reference", "guest__email", "guests__last_name")
    ordering_fields = ("check_in", "check_out", "created_at", "total_amount")
    ordering = ("-created_at",)

    def get_queryset(self):
        user = self.request.user
        if getattr(self.request, "swagger_fake_view", False):
            return Booking.objects.none()
        if user.is_authenticated and user.is_property_user:
            queryset = Booking.objects.filter(hotel__in=managed_hotels(user))
        else:
            queryset = Booking.objects.filter(guest=user)
        return queryset.select_related("room", "hotel", "guest").prefetch_related("guests")

    def destroy(self, request, *args, **kwargs):
        booking = self.get_object()
        try:
            cancel_booking(booking)
        except DjangoValidationError as error:
            return Response({"detail": error.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    queryset = Payment.objects.none()
    lookup_value_regex = r"\d+"
    permission_classes = [IsAuthenticated, IsPropertyStaffOrReadOnly]
    filterset_class = PaymentFilter
    search_fields = ("transaction_id", "booking__reference")
    ordering_fields = ("created_at", "amount")
    ordering = ("-created_at",)

    def get_queryset(self):
        user = self.request.user
        if getattr(self.request, "swagger_fake_view", False):
            return Payment.objects.none()
        if user.is_authenticated and user.is_property_user:
            queryset = Payment.objects.filter(booking__hotel__in=managed_hotels(user))
        else:
            queryset = Payment.objects.filter(booking__guest=user)
        return queryset.select_related("booking", "booking__hotel")

    def perform_create(self, serializer):
        serializer.save(recorded_by=self.request.user)
