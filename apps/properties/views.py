from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.accounts.models import Role
from apps.accounts.permissions import RoleRequiredMixin, managed_hotels

from .forms import HotelForm, RoomForm, RoomTypeForm
from .models import Hotel, Room, RoomType


class ScopedQuerysetMixin:
    hotel_lookup = "pk"

    def scoped_hotels(self):
        user = self.request.user
        if user.is_authenticated and user.is_property_user:
            return managed_hotels(user)
        return Hotel.objects.filter(is_active=True)

    def get_queryset(self):
        qs = super().get_queryset()
        lookup = f"{self.hotel_lookup}__in"
        return qs.filter(**{lookup: self.scoped_hotels().values("pk")})


class HotelListView(ListView):
    model = Hotel
    template_name = "properties/hotel_list.html"
    context_object_name = "hotels"

    def get_queryset(self):
        user = self.request.user
        qs = managed_hotels(user) if user.is_authenticated and user.is_property_user else Hotel.objects.filter(is_active=True)
        query = self.request.GET.get("q")
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(city__icontains=query) | Q(address__icontains=query))
        property_type = self.request.GET.get("type")
        if property_type in Hotel.PropertyType.values:
            qs = qs.filter(property_type=property_type)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["type_choices"] = Hotel.PropertyType.choices
        return context


class HotelDetailView(DetailView):
    model = Hotel
    template_name = "properties/hotel_detail.html"
    context_object_name = "hotel"

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_property_user:
            return managed_hotels(user)
        return Hotel.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["room_types"] = self.object.room_types.prefetch_related("rooms__images")
        context["reviews"] = self.object.reviews.select_related("user").order_by("-created_at")[:5]
        return context


class HotelCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = Hotel
    form_class = HotelForm
    template_name = "properties/hotel_form.html"
    success_url = reverse_lazy("properties:hotel_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        if self.request.user.is_owner:
            form.instance.owner = self.request.user
        messages.success(self.request, "Property created")
        return super().form_valid(form)


class HotelUpdateView(LoginRequiredMixin, RoleRequiredMixin, ScopedQuerysetMixin, UpdateView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = Hotel
    form_class = HotelForm
    template_name = "properties/hotel_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_success_url(self):
        return self.object.get_absolute_url()


class HotelDeleteView(LoginRequiredMixin, RoleRequiredMixin, ScopedQuerysetMixin, DeleteView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = Hotel
    template_name = "properties/hotel_confirm_delete.html"
    success_url = reverse_lazy("properties:hotel_list")


class RoomTypeListView(ListView):
    model = RoomType
    template_name = "properties/roomtype_list.html"
    context_object_name = "room_types"

    def get_queryset(self):
        user = self.request.user
        hotels = managed_hotels(user) if user.is_authenticated and user.is_property_user else Hotel.objects.filter(is_active=True)
        return RoomType.objects.filter(hotel__in=hotels).select_related("hotel")


class RoomTypeCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = RoomType
    form_class = RoomTypeForm
    template_name = "properties/roomtype_form.html"
    success_url = reverse_lazy("properties:roomtype_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["hotels"] = managed_hotels(self.request.user)
        return kwargs


class RoomTypeUpdateView(LoginRequiredMixin, RoleRequiredMixin, UpdateView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = RoomType
    form_class = RoomTypeForm
    template_name = "properties/roomtype_form.html"
    success_url = reverse_lazy("properties:roomtype_list")

    def get_queryset(self):
        return RoomType.objects.filter(hotel__in=managed_hotels(self.request.user))

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["hotels"] = managed_hotels(self.request.user)
        return kwargs


class RoomListView(LoginRequiredMixin, ScopedQuerysetMixin, ListView):
    model = Room
    template_name = "properties/room_list.html"
    context_object_name = "rooms"
    hotel_lookup = "hotel"

    def get_queryset(self):
        return super().get_queryset().select_related("hotel", "room_type")


class RoomCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = Room
    form_class = RoomForm
    template_name = "properties/room_form.html"
    success_url = reverse_lazy("properties:room_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["hotels"] = managed_hotels(self.request.user)
        return kwargs


class RoomUpdateView(LoginRequiredMixin, RoleRequiredMixin, UpdateView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = Room
    form_class = RoomForm
    template_name = "properties/room_form.html"
    success_url = reverse_lazy("properties:room_list")

    def get_queryset(self):
        return Room.objects.filter(hotel__in=managed_hotels(self.request.user))

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["hotels"] = managed_hotels(self.request.user)
        return kwargs


class RoomDeleteView(LoginRequiredMixin, RoleRequiredMixin, DeleteView):
    allowed_roles = (Role.ADMIN, Role.OWNER)
    model = Room
    template_name = "properties/room_confirm_delete.html"
    success_url = reverse_lazy("properties:room_list")

    def get_queryset(self):
        return Room.objects.filter(hotel__in=managed_hotels(self.request.user))
