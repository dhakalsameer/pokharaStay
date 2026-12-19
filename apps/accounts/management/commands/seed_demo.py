from datetime import timedelta

from django.core.management.base import BaseCommand
from django.core.management.utils import get_random_secret_key
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.bookings.models import Booking, BookingGuest
from apps.bookings.services import create_booking, generate_reference
from apps.payments.models import Payment
from apps.properties.models import Hotel, PropertyStaff, Room, RoomType


class Command(BaseCommand):
    help = "Create demo users, properties, rooms, bookings and payments"

    @transaction.atomic
    def handle(self, *args, **options):
        if Hotel.objects.exists():
            self.stdout.write("Demo data already exists. Skipping.")
            return

        generated_credentials = {
            "admin": get_random_secret_key(),
            "owner": get_random_secret_key(),
            "staff": get_random_secret_key(),
            "guest": get_random_secret_key(),
        }
        admin = User.objects.create_superuser(
            email="admin@pokharastay.local",
            username="admin",
            password=generated_credentials["admin"],
        )
        owner = User.objects.create_user(
            email="owner@pokharastay.local", username="owner", password=generated_credentials["owner"], role=Role.OWNER
        )
        staff = User.objects.create_user(
            email="staff@pokharastay.local",
            username="staff",
            password=generated_credentials["staff"],
            role=Role.RECEPTIONIST,
        )
        guest = User.objects.create_user(
            email="guest@pokharastay.local", username="guest", password=generated_credentials["guest"], role=Role.CUSTOMER
        )

        hotel = Hotel.objects.create(
            owner=owner,
            name="Lakeside Hotel Pokhara",
            property_type=Hotel.PropertyType.HOTEL,
            description="Family hotel a two-minute walk from Fewa Lake.",
            address="Lakeside Road",
            city="Pokhara",
            phone="+977-61-123456",
        )
        PropertyStaff.objects.create(hotel=hotel, user=staff, role=PropertyStaff.StaffRole.RECEPTIONIST)
        homestay = Hotel.objects.create(
            owner=owner,
            name="Fewa Lake Homestay",
            property_type=Hotel.PropertyType.HOMESTAY,
            description="Quiet homestay with a garden and lake view.",
            address="Phewa Marg",
            city="Pokhara",
        )

        deluxe = RoomType.objects.create(
            hotel=hotel, name="Deluxe Lake View", base_price=6500, capacity=2,
            description="King bed, private balcony", amenities="WiFi, AC, TV",
        )
        standard = RoomType.objects.create(
            hotel=hotel, name="Standard", base_price=3500, capacity=2, amenities="WiFi, TV"
        )
        family = RoomType.objects.create(
            hotel=homestay, name="Family Room", base_price=4500, capacity=4, amenities="WiFi, Kitchen"
        )
        rooms = [
            Room.objects.create(hotel=hotel, room_type=deluxe, room_number="101"),
            Room.objects.create(hotel=hotel, room_type=deluxe, room_number="102"),
            Room.objects.create(hotel=hotel, room_type=standard, room_number="201"),
            Room.objects.create(hotel=homestay, room_type=family, room_number="H1"),
        ]

        today = timezone.localdate()
        create_booking(
            room_id=rooms[0].pk, check_in=today + timedelta(days=3), check_out=today + timedelta(days=6),
            guest=guest, adults=2,
            guest_details={"first_name": "Guest", "last_name": "User", "email": guest.email, "phone": "9800000000"},
        )
        second = create_booking(
            room_id=rooms[1].pk, check_in=today, check_out=today + timedelta(days=2),
            guest=guest, adults=2, confirm=False,
            guest_details={"first_name": "Guest", "last_name": "User", "email": guest.email, "phone": "9800000000"},
        )
        past = Booking.objects.create(
            reference=generate_reference(),
            room=rooms[2],
            hotel=rooms[2].hotel,
            guest=guest,
            created_by=staff,
            check_in=today - timedelta(days=10),
            check_out=today - timedelta(days=8),
            adults=1,
            total_amount=rooms[2].price * 2,
            status=Booking.Status.COMPLETED,
        )
        BookingGuest.objects.create(
            booking=past, first_name="Guest", last_name="User", email=guest.email,
            phone="9800000000", is_primary=True,
        )
        Payment.objects.create(
            booking=past, amount=past.total_amount, method=Payment.Method.CASH,
            status=Payment.Status.COMPLETED, paid_at=timezone.now(), recorded_by=staff,
        )

        self.stdout.write(self.style.SUCCESS("Seeded 2 properties, 4 rooms, 3 bookings."))
        self.stdout.write("Generated demo sign-in credentials (shown once):")
        self.stdout.write(f"admin@pokharastay.local / {generated_credentials['admin']}")
        self.stdout.write(f"owner@pokharastay.local / {generated_credentials['owner']}")
        self.stdout.write(f"staff@pokharastay.local / {generated_credentials['staff']}")
        self.stdout.write(f"guest@pokharastay.local / {generated_credentials['guest']}")
