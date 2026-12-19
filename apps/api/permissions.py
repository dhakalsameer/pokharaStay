from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.accounts.permissions import can_manage_hotel
from apps.bookings.permissions import can_access_booking


class IsAdminOrOwnerOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return user.is_authenticated and (user.is_admin or user.is_owner)


class IsPropertyStaffOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return user.is_authenticated and user.is_property_user

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return can_manage_hotel(request.user, obj.booking.hotel)


class CanManageBooking(BasePermission):
    def has_object_permission(self, request, view, obj):
        if not can_access_booking(request.user, obj):
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.method == "DELETE":
            return obj.guest_id == request.user.id or can_manage_hotel(request.user, obj.hotel)
        return can_manage_hotel(request.user, obj.hotel)
