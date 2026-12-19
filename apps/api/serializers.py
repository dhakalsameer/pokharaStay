from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User
from apps.bookings.models import Booking, BookingGuest
from apps.bookings.permissions import can_access_booking
from apps.bookings.services import create_booking as create_booking_service
from apps.bookings.services import overlapping_bookings, validate_dates
from apps.payments.models import Payment
from apps.properties.models import Hotel, Room, RoomType


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "role")
        read_only_fields = fields


class RoomTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomType
        fields = ("id", "hotel", "name", "description", "base_price", "capacity", "amenities")
        extra_kwargs = {"hotel": {"required": False}}

    def validate_hotel(self, value):
        from apps.accounts.permissions import managed_hotels

        request = self.context.get("request")
        if request and value not in managed_hotels(request.user):
            raise serializers.ValidationError("You do not manage this hotel")
        return value


class AvailabilityQuerySerializer(serializers.Serializer):
    check_in = serializers.DateField()
    check_out = serializers.DateField()
    hotel = serializers.IntegerField(required=False)
    name = serializers.CharField(required=False, allow_blank=True, help_text="Filter by property name")
    city = serializers.CharField(required=False, allow_blank=True)
    guests = serializers.IntegerField(min_value=1, default=1)

    def validate(self, attrs):
        try:
            validate_dates(attrs["check_in"], attrs["check_out"])
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return attrs


class HotelSerializer(serializers.ModelSerializer):
    room_types = RoomTypeSerializer(many=True, read_only=True)
    average_rating = serializers.FloatField(read_only=True)
    owner = UserSummarySerializer(read_only=True)

    class Meta:
        model = Hotel
        fields = (
            "id",
            "name",
            "slug",
            "property_type",
            "description",
            "address",
            "city",
            "phone",
            "email",
            "image",
            "is_active",
            "owner",
            "average_rating",
            "room_types",
        )
        read_only_fields = ("slug", "owner", "average_rating", "room_types")


class RoomSerializer(serializers.ModelSerializer):
    price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    hotel_name = serializers.CharField(source="hotel.name", read_only=True)
    room_type_name = serializers.CharField(source="room_type.name", read_only=True)

    class Meta:
        model = Room
        fields = (
            "id",
            "hotel",
            "hotel_name",
            "room_type",
            "room_type_name",
            "room_number",
            "price",
            "price_override",
            "status",
            "is_active",
        )

    def validate(self, attrs):
        hotel = attrs.get("hotel", getattr(self.instance, "hotel", None))
        room_type = attrs.get("room_type", getattr(self.instance, "room_type", None))
        if hotel and room_type and room_type.hotel_id != hotel.id:
            raise serializers.ValidationError("Room type must belong to the selected hotel")
        return attrs


class BookingGuestSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingGuest
        fields = ("id", "first_name", "last_name", "email", "phone", "is_primary")
        extra_kwargs = {"is_primary": {"read_only": True}}


class BookingSerializer(serializers.ModelSerializer):
    guests = BookingGuestSerializer(many=True, read_only=True)
    primary_guest = BookingGuestSerializer(write_only=True)
    guest = UserSummarySerializer(read_only=True)
    nights = serializers.IntegerField(read_only=True)
    total_paid = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    reference = serializers.CharField(read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "reference",
            "room",
            "hotel",
            "guest",
            "primary_guest",
            "guests",
            "check_in",
            "check_out",
            "nights",
            "adults",
            "children",
            "total_amount",
            "total_paid",
            "balance",
            "status",
            "special_requests",
            "created_at",
        )
        read_only_fields = ("hotel", "total_amount", "status", "created_at", "guest", "nights")
        extra_kwargs = {"room": {"required": True}}

    def validate(self, attrs):
        check_in = attrs.get("check_in", getattr(self.instance, "check_in", None))
        check_out = attrs.get("check_out", getattr(self.instance, "check_out", None))
        room = attrs.get("room", getattr(self.instance, "room", None))
        try:
            validate_dates(check_in, check_out)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        if self.instance and room and room.hotel_id != self.instance.hotel_id:
            raise serializers.ValidationError("Room must belong to the booking's hotel")
        if room and check_in and check_out:
            if room.status != Room.Status.AVAILABLE or not room.is_active:
                raise serializers.ValidationError("This room is not available")
            conflict = overlapping_bookings(
                room,
                check_in,
                check_out,
                exclude_pk=getattr(self.instance, "pk", None),
            )
            if conflict.exists():
                raise serializers.ValidationError("This room is already booked for these dates")
        if room and attrs.get("adults", 1) + attrs.get("children", 0) > room.room_type.capacity:
            raise serializers.ValidationError("Number of guests exceeds room capacity")
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        primary_guest = validated_data.pop("primary_guest")
        request = self.context["request"]
        booking = create_booking_service(
            room_id=validated_data["room"].id,
            check_in=validated_data["check_in"],
            check_out=validated_data["check_out"],
            adults=validated_data.get("adults", 1),
            children=validated_data.get("children", 0),
            special_requests=validated_data.get("special_requests", ""),
            guest=request.user if request.user.is_customer else None,
            created_by=request.user,
            guest_details=primary_guest,
        )
        return booking

    def update(self, instance, validated_data):
        validated_data.pop("primary_guest", None)
        booking = super().update(instance, validated_data)
        booking.total_amount = booking.room.price * booking.nights
        booking.save(update_fields=["total_amount"])
        return booking


class PaymentSerializer(serializers.ModelSerializer):
    def validate_booking(self, value):
        request = self.context.get("request")
        if request and not can_access_booking(request.user, value):
            raise serializers.ValidationError("You do not have access to this booking")
        return value

    class Meta:
        model = Payment
        fields = (
            "id",
            "booking",
            "amount",
            "method",
            "status",
            "transaction_id",
            "paid_at",
            "notes",
            "created_at",
        )
        read_only_fields = ("paid_at", "created_at")

    def validate(self, attrs):
        status = attrs.get("status", Payment.Status.PENDING)
        if attrs.get("amount", 0) <= 0:
            raise serializers.ValidationError("Amount must be greater than zero")
        booking = attrs.get("booking", getattr(self.instance, "booking", None))
        if booking and attrs.get("status") == Payment.Status.COMPLETED:
            if booking.balance < attrs["amount"]:
                raise serializers.ValidationError("Payment exceeds the booking balance")
        if status == Payment.Status.COMPLETED and not attrs.get("paid_at"):
            attrs["paid_at"] = timezone.now()
        return attrs
