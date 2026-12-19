from django import forms

from .models import Hotel, Room, RoomType


class HotelForm(forms.ModelForm):
    class Meta:
        model = Hotel
        fields = (
            "owner",
            "name",
            "property_type",
            "description",
            "address",
            "city",
            "phone",
            "email",
            "image",
            "is_active",
        )
        widgets = {
            "owner": forms.Select(attrs={"class": "form-select"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "property_type": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "address": forms.TextInput(attrs={"class": "form-control"}),
            "city": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and not user.is_superuser and not user.is_admin:
            self.fields["owner"].initial = user
            self.fields["owner"].widget = forms.HiddenInput()
            self.fields.pop("is_active", None)


class RoomTypeForm(forms.ModelForm):
    def __init__(self, *args, hotels=None, **kwargs):
        super().__init__(*args, **kwargs)
        if hotels is not None:
            self.fields["hotel"].queryset = hotels

    class Meta:
        model = RoomType
        fields = ("hotel", "name", "description", "base_price", "capacity", "amenities")
        widgets = {
            "hotel": forms.Select(attrs={"class": "form-select"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "base_price": forms.NumberInput(attrs={"class": "form-control"}),
            "capacity": forms.NumberInput(attrs={"class": "form-control"}),
            "amenities": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ("hotel", "room_type", "room_number", "price_override", "status", "is_active")
        widgets = {
            "hotel": forms.Select(attrs={"class": "form-select"}),
            "room_type": forms.Select(attrs={"class": "form-select"}),
            "room_number": forms.TextInput(attrs={"class": "form-control"}),
            "price_override": forms.NumberInput(attrs={"class": "form-control"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, hotels=None, **kwargs):
        super().__init__(*args, **kwargs)
        if hotels is not None:
            self.fields["hotel"].queryset = hotels
        hotel_queryset = hotels if hotels is not None else Hotel.objects.none()
        self.fields["room_type"].queryset = RoomType.objects.filter(hotel__in=hotel_queryset)

    def clean(self):
        cleaned_data = super().clean()
        hotel = cleaned_data.get("hotel")
        room_type = cleaned_data.get("room_type")
        if hotel and room_type and room_type.hotel_id != hotel.id:
            self.add_error("room_type", "Select a room type that belongs to this hotel")
        return cleaned_data
