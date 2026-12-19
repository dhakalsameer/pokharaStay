import threading
from datetime import timedelta

from django.contrib.postgres.constraints import ExclusionConstraint
from django.core.exceptions import ValidationError
from django.core.management.utils import get_random_secret_key
from django.db import IntegrityError, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.properties.models import Hotel, Room, RoomType

from .models import ACTIVE_STATUSES, Booking
from .services import cancel_booking, create_booking, get_available_rooms

TEST_SECRET = get_random_secret_key()


def make_property():
    owner = User.objects.create_user(email="owner@example.com", password=TEST_SECRET)
    hotel = Hotel.objects.create(
        owner=owner,
        name="Lakeside Stay",
        property_type=Hotel.PropertyType.HOTEL,
        address="Lakeside, Pokhara",
    )
    room_type = RoomType.objects.create(hotel=hotel, name="Deluxe", base_price=5000, capacity=2)
    room = Room.objects.create(hotel=hotel, room_type=room_type, room_number="101")
    return hotel, room


class BookingServiceTests(TestCase):
    def setUp(self):
        self.hotel, self.room = make_property()
        self.guest = User.objects.create_user(email="guest@example.com", password=TEST_SECRET)
        self.check_in = timezone.localdate() + timedelta(days=2)
        self.check_out = self.check_in + timedelta(days=3)

    def book(self, check_in=None, check_out=None, **kwargs):
        return create_booking(
            room_id=self.room.pk,
            check_in=check_in or self.check_in,
            check_out=check_out or self.check_out,
            guest=self.guest,
            **kwargs,
        )

    def test_booking_price_is_nights_times_room_price(self):
        booking = self.book()
        self.assertEqual(booking.nights, 3)
        self.assertEqual(booking.total_amount, 15000)
        self.assertEqual(booking.hotel, self.hotel)
        self.assertEqual(booking.guests.count(), 1)
        self.assertTrue(booking.reference.startswith("PS-"))

    def test_overlapping_booking_is_rejected_by_service(self):
        self.book()
        with self.assertRaises(ValidationError):
            self.book(
                check_in=self.check_in + timedelta(days=1),
                check_out=self.check_out + timedelta(days=1),
            )
        self.assertEqual(Booking.objects.filter(room=self.room).count(), 1)

    def test_back_to_back_dates_are_allowed(self):
        self.book()
        booking = self.book(check_in=self.check_out, check_out=self.check_out + timedelta(days=2))
        self.assertEqual(booking.nights, 2)

    def test_direct_overlap_is_blocked_by_postgres_constraint(self):
        self.book()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.create(
                reference="PS-DIRECT-OVERLAP",
                room=self.room,
                hotel=self.hotel,
                guest=self.guest,
                check_in=self.check_in + timedelta(days=1),
                check_out=self.check_out - timedelta(days=1),
                status=Booking.Status.CONFIRMED,
            )
        self.assertTrue(
            any(isinstance(c, ExclusionConstraint) for c in Booking._meta.constraints)
        )

    def test_cancelled_booking_releases_room(self):
        booking = self.book()
        cancel_booking(booking)
        self.assertFalse(Booking.objects.filter(pk=booking.pk, status__in=ACTIVE_STATUSES).exists())
        again = self.book()
        self.assertNotEqual(again.pk, booking.pk)

    def test_search_excludes_booked_room_for_overlap_only(self):
        self.book()
        self.assertNotIn(
            self.room,
            get_available_rooms(self.check_in, self.check_out),
        )
        self.assertIn(
            self.room,
            get_available_rooms(self.check_out, self.check_out + timedelta(days=1)),
        )

    def test_search_can_filter_by_property_name(self):
        other = Room.objects.create(
            hotel=self.hotel,
            room_type=RoomType.objects.create(hotel=self.hotel, name="Family", base_price=7000, capacity=4),
            room_number="102",
        )
        other_hotel = Hotel.objects.create(
            owner=self.hotel.owner,
            name="Hidden Ridge Homestay",
            property_type=Hotel.PropertyType.HOMESTAY,
            address="Sarangkot, Pokhara",
        )
        other_type = RoomType.objects.create(hotel=other_hotel, name="Standard", base_price=3000, capacity=2)
        hidden_room = Room.objects.create(hotel=other_hotel, room_type=other_type, room_number="S1")
        results = get_available_rooms(self.check_out, self.check_out + timedelta(days=1), hotel_name="Lakeside")
        self.assertIn(self.room, results)
        self.assertIn(other, results)
        self.assertNotIn(hidden_room, results)


class ConcurrentBookingTests(TransactionTestCase):
    def setUp(self):
        self.hotel, self.room = make_property()
        self.guests = [
            User.objects.create_user(email=f"guest{i}@example.com", password=TEST_SECRET)
            for i in range(2)
        ]
        self.check_in = timezone.localdate() + timedelta(days=5)
        self.check_out = self.check_in + timedelta(days=2)

    def test_only_one_of_two_concurrent_bookings_succeeds(self):
        barrier = threading.Barrier(2)
        successes = []
        failures = []

        def book(guest):
            try:
                connections.close_all()
                barrier.wait(timeout=15)
                successes.append(
                    create_booking(
                        room_id=self.room.pk,
                        check_in=self.check_in,
                        check_out=self.check_out,
                        guest=guest,
                    ).pk
                )
            except Exception as error:
                failures.append(error)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=book, args=(guest,)) for guest in self.guests]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertEqual(len(successes), 1, f"successes={successes}, failures={failures}")
        self.assertEqual(len(failures), 1)
        self.assertEqual(
            Booking.objects.filter(
                room=self.room,
                status__in=ACTIVE_STATUSES,
                check_in=self.check_in,
                check_out=self.check_out,
            ).count(),
            1,
        )
