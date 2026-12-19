from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Hotel(models.Model):
    class PropertyType(models.TextChoices):
        HOTEL = "hotel", "Hotel"
        HOMESTAY = "homestay", "Homestay"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_hotels",
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    property_type = models.CharField(max_length=20, choices=PropertyType.choices)
    description = models.TextField(blank=True)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100, default="Pokhara")
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    image = models.ImageField(upload_to="hotels/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "hotel"
            slug = base_slug
            counter = 1
            while Hotel.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("properties:hotel_detail", kwargs={"pk": self.pk})

    @property
    def average_rating(self):
        result = self.reviews.aggregate(models.Avg("rating"))["rating__avg"]
        return round(result, 1) if result else None


class PropertyStaff(models.Model):
    class StaffRole(models.TextChoices):
        MANAGER = "manager", "Manager"
        RECEPTIONIST = "receptionist", "Receptionist"

    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="staff_members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_assignments",
    )
    role = models.CharField(max_length=20, choices=StaffRole.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["hotel", "user"], name="unique_hotel_staff"),
        ]

    def __str__(self):
        return f"{self.user.email} @ {self.hotel.name}"


class RoomType(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="room_types")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    capacity = models.PositiveIntegerField(default=2)
    amenities = models.TextField(blank=True)

    class Meta:
        ordering = ["base_price"]
        constraints = [
            models.UniqueConstraint(fields=["hotel", "name"], name="unique_room_type_per_hotel"),
        ]

    def __str__(self):
        return f"{self.hotel.name} - {self.name}"


class Room(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        MAINTENANCE = "maintenance", "Maintenance"
        BLOCKED = "blocked", "Blocked"

    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="rooms")
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT, related_name="rooms")
    room_number = models.CharField(max_length=20)
    price_override = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["room_number"]
        constraints = [
            models.UniqueConstraint(fields=["hotel", "room_number"], name="unique_room_number_per_hotel"),
        ]

    def __str__(self):
        return f"{self.room_number} ({self.room_type.name})"

    @property
    def price(self):
        return self.price_override or self.room_type.base_price

    def get_absolute_url(self):
        return reverse("properties:hotel_detail", kwargs={"pk": self.hotel_id})


class RoomImage(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="rooms/")
    caption = models.CharField(max_length=100, blank=True)
    is_primary = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "uploaded_at"]

    def __str__(self):
        return f"Image for {self.room.room_number}"
