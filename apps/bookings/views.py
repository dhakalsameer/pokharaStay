from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from apps.accounts.permissions import managed_hotels
from apps.properties.models import Room

from .forms import BookingForm, SearchForm
from .models import Booking
from .permissions import can_access_booking
from .services import cancel_booking as cancel_booking_service
from .services import create_booking as create_booking_service
from .services import get_available_rooms


def default_dates():
    today = timezone.localdate()
    return {
        "check_in": today + timedelta(days=1),
        "check_out": today + timedelta(days=3),
    }


def search_rooms(request):
    form = SearchForm(request.GET or None, initial=default_dates())
    results = []
    if request.GET and form.is_valid():
        data = form.cleaned_data
        rooms = get_available_rooms(
            data["check_in"],
            data["check_out"],
            city=data.get("city"),
            hotel_name=data.get("hotel"),
            guests=data["guests"],
        )
        grouped = {}
        for room in rooms:
            grouped.setdefault(room.hotel, []).append(room)
        results = list(grouped.items())
    return render(
        request,
        "bookings/search.html",
        {"form": form, "results": results, "searched": bool(request.GET)},
    )


@login_required
def create_booking(request, room_pk):
    room = get_object_or_404(
        Room,
        pk=room_pk,
        is_active=True,
        status=Room.Status.AVAILABLE,
        hotel__is_active=True,
    )
    initial = default_dates()
    initial.update({"check_in": request.GET.get("check_in", initial["check_in"])})
    initial.update({"check_out": request.GET.get("check_out", initial["check_out"])})
    user = request.user
    initial.update(
        {
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone": user.phone,
        }
    )

    if request.method == "POST":
        form = BookingForm(request.POST, room=room)
        if form.is_valid():
            data = form.cleaned_data
            try:
                booking = create_booking_service(
                    room_id=room.pk,
                    check_in=data["check_in"],
                    check_out=data["check_out"],
                    adults=data["adults"],
                    children=data["children"],
                    special_requests=data["special_requests"],
                    guest=user if user.is_customer else None,
                    created_by=user,
                    guest_details={
                        "first_name": data["first_name"],
                        "last_name": data["last_name"],
                        "email": data["email"],
                        "phone": data["phone"],
                    },
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, f"Booking {booking.reference} confirmed")
                return HttpResponseRedirect(reverse("bookings:detail", kwargs={"pk": booking.pk}))
    else:
        form = BookingForm(initial=initial, room=room)

    return render(request, "bookings/booking_form.html", {"form": form, "room": room})


class BookingListView(LoginRequiredMixin, ListView):
    model = Booking
    template_name = "bookings/booking_list.html"
    context_object_name = "bookings"

    def get_queryset(self):
        user = self.request.user
        if user.is_property_user:
            qs = Booking.objects.filter(hotel__in=managed_hotels(user))
        else:
            qs = Booking.objects.filter(guest=user)
        status = self.request.GET.get("status")
        if status in Booking.Status.values:
            qs = qs.filter(status=status)
        return qs.select_related("room", "hotel", "guest").order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = Booking.Status.choices
        return context


class BookingDetailView(LoginRequiredMixin, DetailView):
    model = Booking
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"

    def get_object(self, queryset=None):
        booking = super().get_object(queryset)
        if not can_access_booking(self.request.user, booking):
            raise PermissionDenied("You cannot view this booking")
        return booking


@require_POST
@login_required
def cancel_booking(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not can_access_booking(request.user, booking):
        raise PermissionDenied("You cannot cancel this booking")
    try:
        cancel_booking_service(booking)
        messages.success(request, f"Booking {booking.reference} cancelled")
    except ValidationError as error:
        messages.error(request, "This booking has already been cancelled or cannot be cancelled.")
    return HttpResponseRedirect(reverse_lazy("bookings:detail", kwargs={"pk": booking.pk}))


@login_required
def booking_confirmation(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not can_access_booking(request.user, booking):
        raise PermissionDenied("You cannot view this confirmation")
    return render(
        request,
        "bookings/booking_confirmation.html",
        {"booking": booking, "guests": booking.guests.all()},
    )
