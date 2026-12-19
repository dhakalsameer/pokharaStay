from django.contrib import admin

from .models import Hotel, PropertyStaff, Room, RoomImage, RoomType


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "property_type", "city", "is_active")
    list_filter = ("property_type", "is_active", "city")
    search_fields = ("name", "address", "owner__email")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(PropertyStaff)
class PropertyStaffAdmin(admin.ModelAdmin):
    list_display = ("user", "hotel", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("user__email", "hotel__name")


@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "hotel", "base_price", "capacity")
    list_filter = ("hotel",)
    search_fields = ("name", "hotel__name")


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("room_number", "hotel", "room_type", "price", "status", "is_active")
    list_filter = ("status", "hotel", "is_active")
    search_fields = ("room_number", "hotel__name")


@admin.register(RoomImage)
class RoomImageAdmin(admin.ModelAdmin):
    list_display = ("room", "caption", "is_primary")
