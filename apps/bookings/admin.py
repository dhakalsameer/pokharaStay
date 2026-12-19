from django.contrib import admin

from .models import Booking, BookingGuest


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("reference", "hotel", "room", "guest", "check_in", "check_out", "status", "total_amount")
    list_filter = ("status", "hotel", "check_in")
    search_fields = ("reference", "guest__email", "guests__last_name")
    readonly_fields = ("reference", "created_at", "updated_at", "cancelled_at")
    date_hierarchy = "check_in"


@admin.register(BookingGuest)
class BookingGuestAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "booking", "is_primary")
    search_fields = ("first_name", "last_name", "email")
