from apps.accounts.permissions import can_manage_hotel


def can_access_booking(user, booking):
    if not user.is_authenticated:
        return False
    if user.is_admin or booking.guest_id == user.id or booking.created_by_id == user.id:
        return True
    return can_manage_hotel(user, booking.hotel)
