import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.properties.models import Room

from .models import ACTIVE_STATUSES, Booking, BookingGuest


def validate_dates(check_in, check_out):
    if not check_in or not check_out:
        raise ValidationError("Check-in and check-out dates are required")
    if check_out <= check_in:
        raise ValidationError("Check-out must be after check-in")
    if check_in < timezone.localdate():
        raise ValidationError("Check-in cannot be in the past")


def generate_reference():
    return f"PS-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"


def get_available_rooms(check_in, check_out, *, hotel=None, city=None, hotel_name=None, guests=1):
    validate_dates(check_in, check_out)
    overlapping_room_ids = Booking.objects.filter(
        status__in=ACTIVE_STATUSES,
        check_in__lt=check_out,
        check_out__gt=check_in,
    ).values_list("room_id", flat=True)

    rooms = (
        Room.objects.filter(
            is_active=True,
            status=Room.Status.AVAILABLE,
        )
        .exclude(id__in=overlapping_room_ids)
        .select_related("hotel", "room_type")
        .prefetch_related("images")
    )
    if hotel is not None:
        rooms = rooms.filter(hotel=hotel)
    if city:
        rooms = rooms.filter(hotel__city__icontains=city)
    if hotel_name:
        rooms = rooms.filter(hotel__name__icontains=hotel_name)
    if guests:
        rooms = rooms.filter(room_type__capacity__gte=guests)
    return rooms.order_by("hotel__name", "room_type__base_price")


@transaction.atomic
def create_booking(
    *,
    room_id,
    check_in,
    check_out,
    guest=None,
    adults=1,
    children=0,
    special_requests="",
    created_by=None,
    guest_details=None,
    confirm=True,
):
    validate_dates(check_in, check_out)

    room = Room.objects.select_for_update().select_related("room_type", "hotel").get(pk=room_id)
    if not room.is_active or room.status != Room.Status.AVAILABLE:
        raise ValidationError("This room is not available for booking")

    conflict = Booking.objects.filter(
        room=room,
        status__in=ACTIVE_STATUSES,
        check_in__lt=check_out,
        check_out__gt=check_in,
    ).exists()
    if conflict:
        raise ValidationError("This room is already booked for the selected dates")

    nights = (check_out - check_in).days
    booking = Booking.objects.create(
        reference=generate_reference(),
        room=room,
        hotel=room.hotel,
        guest=guest,
        check_in=check_in,
        check_out=check_out,
        adults=adults,
        children=children,
        total_amount=room.price * nights,
        status=Booking.Status.CONFIRMED if confirm else Booking.Status.PENDING,
        special_requests=special_requests,
        created_by=created_by,
    )

    details = guest_details or {}
    BookingGuest.objects.create(
        booking=booking,
        first_name=details.get("first_name") or (guest.first_name if guest else ""),
        last_name=details.get("last_name") or (guest.last_name if guest else ""),
        email=details.get("email") or (guest.email if guest else ""),
        phone=details.get("phone") or (guest.phone if guest else ""),
        is_primary=True,
    )
    return booking


@transaction.atomic
def cancel_booking(booking):
    locked = Booking.objects.select_for_update().get(pk=booking.pk)
    if locked.status == Booking.Status.CANCELLED:
        raise ValidationError("Booking is already cancelled")
    locked.cancel()
    return locked


def overlapping_bookings(room, check_in, check_out, exclude_pk=None):
    qs = Booking.objects.filter(
        room=room,
        status__in=ACTIVE_STATUSES,
        check_in__lt=check_out,
        check_out__gt=check_in,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs
