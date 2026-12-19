from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.management.utils import get_random_secret_key
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.bookings.services import create_booking
from apps.properties.models import Hotel, Room, RoomType

from .models import Invoice, Payment

TEST_SECRET = get_random_secret_key()


class PaymentTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(email="owner@example.com", password=TEST_SECRET)
        hotel = Hotel.objects.create(owner=owner, name="Stay", property_type="hotel", address="Pokhara")
        room_type = RoomType.objects.create(hotel=hotel, name="Deluxe", base_price=1000, capacity=2)
        room = Room.objects.create(hotel=hotel, room_type=room_type, room_number="101")
        self.customer = User.objects.create_user(email="guest@example.com", password=TEST_SECRET)
        self.other = User.objects.create_user(email="other@example.com", password=TEST_SECRET)
        check_in = timezone.localdate() + timedelta(days=1)
        self.booking = create_booking(
            room_id=room.pk,
            check_in=check_in,
            check_out=check_in + timedelta(days=2),
            guest=self.customer,
        )

    def test_completed_payment_sets_paid_at(self):
        payment = Payment(
            booking=self.booking,
            amount=2000,
            method=Payment.Method.CASH,
            status=Payment.Status.COMPLETED,
        )
        payment.full_clean()
        payment.save()
        self.assertIsNotNone(payment.paid_at)
        self.assertEqual(self.booking.total_paid, 2000)

    def test_completed_payment_cannot_exceed_booking_balance(self):
        payment = Payment(
            booking=self.booking,
            amount=self.booking.total_amount + 1,
            method=Payment.Method.CASH,
            status=Payment.Status.COMPLETED,
        )
        with self.assertRaises(ValidationError):
            payment.full_clean()

    def test_invoice_is_accessible_to_guest_only(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("payments:invoice", args=[self.booking.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Invoice.objects.filter(booking=self.booking).exists())

        self.client.force_login(self.other)
        response = self.client.get(reverse("payments:invoice", args=[self.booking.pk]))
        self.assertEqual(response.status_code, 403)
