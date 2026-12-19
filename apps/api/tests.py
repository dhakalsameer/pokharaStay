from datetime import timedelta

from django.core.management.utils import get_random_secret_key
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.bookings.models import Booking
from apps.bookings.services import create_booking
from apps.properties.models import Hotel, Room, RoomType

TEST_SECRET = get_random_secret_key()


class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="owner@example.com", password=TEST_SECRET, role=Role.OWNER
        )
        self.customer = User.objects.create_user(email="guest@example.com", password=TEST_SECRET)
        self.hotel = Hotel.objects.create(
            owner=self.owner,
            name="Lakeside Stay",
            property_type=Hotel.PropertyType.HOTEL,
            address="Lakeside",
            city="Pokhara",
        )
        self.room_type = RoomType.objects.create(hotel=self.hotel, name="Deluxe", base_price=5000, capacity=2)
        self.room = Room.objects.create(hotel=self.hotel, room_type=self.room_type, room_number="101")

    def test_anonymous_is_denied(self):
        response = self.client.get("/api/v1/hotels/")
        self.assertIn(response.status_code, (401, 403))

    def test_customer_cannot_create_hotel(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            "/api/v1/hotels/",
            {"name": "Hacked", "property_type": "hotel", "address": "Pokhara"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Hotel.objects.filter(name="Hacked").exists())

    def test_owner_creates_hotel_with_own_owner(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            "/api/v1/hotels/",
            {"name": "New Stay", "property_type": "hotel", "address": "Pokhara"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Hotel.objects.get(name="New Stay").owner, self.owner)

    def test_pagination_filtering_and_search(self):
        for i in range(12):
            Hotel.objects.create(
                owner=self.owner,
                name=f"Hotel {i}",
                property_type=Hotel.PropertyType.HOTEL,
                address="Lakeside",
                city="Pokhara" if i % 2 == 0 else "Kathmandu",
            )
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/v1/hotels/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 13)
        self.assertEqual(len(response.data["results"]), 10)

        filtered = self.client.get("/api/v1/hotels/", {"city": "Kathmandu"})
        self.assertEqual(filtered.data["count"], 6)
        searched = self.client.get("/api/v1/hotels/", {"search": "Lakeside Stay"})
        self.assertEqual(searched.data["count"], 1)

    def test_available_rooms_action_excludes_booked_rooms(self):
        check_in = timezone.localdate() + timedelta(days=3)
        check_out = check_in + timedelta(days=2)
        create_booking(
            room_id=self.room.pk,
            check_in=check_in,
            check_out=check_out,
            guest=self.customer,
        )
        self.client.force_authenticate(self.customer)
        response = self.client.get(
            "/api/v1/rooms/available/",
            {"check_in": check_in.isoformat(), "check_out": check_out.isoformat()},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

        free = self.client.get(
            "/api/v1/rooms/available/",
            {
                "check_in": check_out.isoformat(),
                "check_out": (check_out + timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(free.data["count"], 1)

    def test_booking_serializer_rejects_overlap(self):
        check_in = timezone.localdate() + timedelta(days=4)
        check_out = check_in + timedelta(days=2)
        create_booking(room_id=self.room.pk, check_in=check_in, check_out=check_out, guest=self.customer)
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            "/api/v1/bookings/",
            {
                "room": self.room.pk,
                "check_in": check_in.isoformat(),
                "check_out": check_out.isoformat(),
                "adults": 2,
                "primary_guest": {
                    "first_name": "Test",
                    "last_name": "Guest",
                    "email": "guest@example.com",
                    "phone": "9800000000",
                },
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("already booked", str(response.data).lower())
        self.assertEqual(Booking.objects.filter(room=self.room).count(), 1)

    def test_booking_cannot_be_moved_to_another_hotels_room(self):
        other_owner = User.objects.create_user(
            email="other-owner@example.com", password=TEST_SECRET, role=Role.OWNER
        )
        other_hotel = Hotel.objects.create(
            owner=other_owner,
            name="Other Stay",
            property_type=Hotel.PropertyType.HOTEL,
            address="Phewa Lake",
            city="Pokhara",
        )
        other_type = RoomType.objects.create(
            hotel=other_hotel, name="Suite", base_price=9000, capacity=2
        )
        other_room = Room.objects.create(
            hotel=other_hotel, room_type=other_type, room_number="201"
        )
        check_in = timezone.localdate() + timedelta(days=5)
        booking = create_booking(
            room_id=self.room.pk,
            check_in=check_in,
            check_out=check_in + timedelta(days=2),
            guest=self.customer,
        )
        self.client.force_authenticate(self.owner)
        response = self.client.patch(
            f"/api/v1/bookings/{booking.pk}/", {"room": other_room.pk}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        booking.refresh_from_db()
        self.assertEqual(booking.room_id, self.room.pk)

    def test_swagger_schema_is_exposed(self):
        response = self.client.get(reverse("schema"))
        self.assertEqual(response.status_code, 200)
