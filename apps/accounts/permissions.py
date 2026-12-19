from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied

from .models import Role


def role_required(*roles):
    def check(user):
        return user.is_authenticated and (user.is_superuser or user.role in roles)

    return user_passes_test(check)


class RoleRequiredMixin(AccessMixin):
    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_superuser and request.user.role not in self.allowed_roles:
            raise PermissionDenied("You do not have permission for this action")
        return super().dispatch(request, *args, **kwargs)


def can_manage_hotel(user, hotel):
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_admin:
        return True
    if user.is_owner and hotel.owner_id == user.id:
        return True
    return hotel.staff_members.filter(user=user, is_active=True).exists()


def managed_hotels(user):
    from apps.properties.models import Hotel

    if not user.is_authenticated:
        return Hotel.objects.none()
    if user.is_superuser or user.is_admin:
        return Hotel.objects.all()
    if user.is_owner:
        return Hotel.objects.filter(owner=user)
    return Hotel.objects.filter(staff_members__user=user, staff_members__is_active=True).distinct()
