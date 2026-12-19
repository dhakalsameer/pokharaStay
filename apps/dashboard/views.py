import calendar
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.permissions import managed_hotels
from apps.bookings.models import ACTIVE_STATUSES, Booking
from apps.bookings.views import default_dates
from apps.payments.models import Payment
from apps.properties.models import Hotel, Room


def landing(request):
    return render(request, "landing.html", {"dates": default_dates()})


def scoped_bookings(user):
    if user.is_property_user:
        return Booking.objects.filter(hotel__in=managed_hotels(user))
    return Booking.objects.filter(guest=user)


def scoped_hotels(user):
    if user.is_property_user:
        return managed_hotels(user)
    return Hotel.objects.filter(is_active=True)


@login_required
def home(request):
    user = request.user
    today = timezone.localdate()
    week_end = today + timedelta(days=7)
    month_start = today.replace(day=1)
    month_days = calendar.monthrange(today.year, today.month)[1]
    month_end = today.replace(day=month_days)

    bookings = scoped_bookings(user)
    hotels = scoped_hotels(user)
    rooms = Room.objects.filter(hotel__in=hotels, is_active=True, status=Room.Status.AVAILABLE)
    hotel_ids = list(hotels.values_list("id", flat=True))
    occupied_room_ids = Booking.objects.filter(
        hotel_id__in=hotel_ids,
        status__in=ACTIVE_STATUSES,
        check_in__lte=today,
        check_out__gt=today,
    ).values_list("room_id", flat=True)
    available_rooms = rooms.exclude(id__in=occupied_room_ids).count()

    month_bookings = bookings.filter(
        status__in=ACTIVE_STATUSES + ["completed"],
        check_in__lt=month_end,
        check_out__gt=month_start,
    )
    booked_nights = sum(
        (
            min(booking.check_out, month_end) - max(booking.check_in, month_start)
            for booking in month_bookings.only("check_in", "check_out")
        ),
        timedelta(0),
    ).days
    total_room_nights = rooms.count() * month_days
    occupancy = round(booked_nights / total_room_nights * 100, 1) if total_room_nights else 0

    payments = Payment.objects.filter(
        booking__hotel_id__in=hotel_ids,
        status=Payment.Status.COMPLETED,
    )
    revenue = payments.aggregate(total=Sum("amount"))["total"] or 0

    context = {
        "total_reservations": bookings.count(),
        "total_hotels": hotels.count(),
        "total_rooms": rooms.count(),
        "available_rooms": available_rooms,
        "occupancy": occupancy,
        "revenue": revenue,
        "upcoming_checkins": bookings.filter(
            status__in=ACTIVE_STATUSES, check_in__range=(today, week_end)
        ).select_related("room", "hotel")[:10],
        "upcoming_checkouts": bookings.filter(
            status__in=ACTIVE_STATUSES, check_out__range=(today, week_end)
        ).select_related("room", "hotel")[:10],
        "recent_bookings": bookings.select_related("room", "hotel")[:10],
    }
    return render(request, "dashboard/home.html", context)
