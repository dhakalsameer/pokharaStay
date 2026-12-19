from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.generic import DetailView, ListView

from apps.accounts.permissions import managed_hotels
from apps.bookings.models import Booking
from apps.bookings.permissions import can_access_booking

from .forms import PaymentForm
from .models import Invoice, Payment


class PaymentListView(LoginRequiredMixin, ListView):
    model = Payment
    template_name = "payments/payment_list.html"
    context_object_name = "payments"

    def get_queryset(self):
        user = self.request.user
        if user.is_property_user:
            qs = Payment.objects.filter(booking__hotel__in=managed_hotels(user))
        else:
            qs = Payment.objects.filter(booking__guest=user)
        return qs.select_related("booking", "booking__hotel")


class PaymentDetailView(LoginRequiredMixin, DetailView):
    model = Payment
    template_name = "payments/payment_detail.html"
    context_object_name = "payment"

    def get_object(self, queryset=None):
        payment = super().get_object(queryset)
        if not can_access_booking(self.request.user, payment.booking):
            raise PermissionDenied("You cannot view this payment")
        return payment


def record_payment(request, booking_pk):
    if not request.user.is_property_user:
        raise PermissionDenied("Only property staff can record payments")
    booking = get_object_or_404(Booking, pk=booking_pk)
    if not can_access_booking(request.user, booking):
        raise PermissionDenied("You cannot record a payment for this booking")

    if request.method == "POST":
        form = PaymentForm(request.POST)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.booking = booking
            payment.recorded_by = request.user
            payment.full_clean()
            payment.save()
            messages.success(request, "Payment recorded")
            return HttpResponseRedirect(reverse("bookings:detail", kwargs={"pk": booking.pk}))
    else:
        form = PaymentForm(initial={"amount": booking.balance})
    return render(request, "payments/payment_form.html", {"form": form, "booking": booking})


def invoice_pdf(request, booking_pk):
    booking = get_object_or_404(Booking, pk=booking_pk)
    if not can_access_booking(request.user, booking):
        raise PermissionDenied("You cannot view this invoice")
    invoice, _ = Invoice.objects.get_or_create(
        booking=booking,
        defaults={
            "subtotal": booking.total_amount,
            "generated_by": request.user if request.user.is_authenticated else None,
        },
    )
    return render(
        request,
        "payments/invoice.html",
        {"invoice": invoice, "booking": booking, "payments": booking.payments.all()},
    )
