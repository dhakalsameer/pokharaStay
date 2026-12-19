from django_filters import rest_framework as filters

from apps.bookings.models import Booking
from apps.payments.models import Payment
from apps.properties.models import Hotel, Room, RoomType


class HotelFilter(filters.FilterSet):
    name = filters.CharFilter(field_name="name", lookup_expr="icontains")

    class Meta:
        model = Hotel
        fields = ("city", "property_type", "name", "owner")


class RoomTypeFilter(filters.FilterSet):
    class Meta:
        model = RoomType
        fields = ("hotel",)


class RoomFilter(filters.FilterSet):
    class Meta:
        model = Room
        fields = ("hotel", "status", "room_type")


class BookingFilter(filters.FilterSet):
    check_in_after = filters.DateFilter(field_name="check_in", lookup_expr="gte")
    check_in_before = filters.DateFilter(field_name="check_in", lookup_expr="lte")
    check_out_after = filters.DateFilter(field_name="check_out", lookup_expr="gte")
    check_out_before = filters.DateFilter(field_name="check_out", lookup_expr="lte")

    class Meta:
        model = Booking
        fields = ("status", "hotel", "room", "guest", "check_in", "check_out")


class PaymentFilter(filters.FilterSet):
    class Meta:
        model = Payment
        fields = ("status", "method", "booking")
