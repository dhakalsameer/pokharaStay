from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from apps.bookings.models import Booking
from apps.properties.models import Hotel

from .forms import ReviewForm


@login_required
def create_review(request, hotel_pk):
    hotel = get_object_or_404(Hotel, pk=hotel_pk, is_active=True)
    has_stayed = Booking.objects.filter(
        hotel=hotel,
        guest=request.user,
        status__in=[Booking.Status.COMPLETED, Booking.Status.CHECKED_IN],
    ).exists()
    if not has_stayed:
        raise PermissionDenied("You can review a property only after staying there")

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.hotel = hotel
            review.user = request.user
            review.save()
            messages.success(request, "Thank you for your review")
            return HttpResponseRedirect(hotel.get_absolute_url())
    else:
        form = ReviewForm()
    return render(request, "reviews/review_form.html", {"form": form, "hotel": hotel})
