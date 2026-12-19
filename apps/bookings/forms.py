from django import forms
from django.core.exceptions import ValidationError

from apps.properties.models import Room

from .services import overlapping_bookings, validate_dates


class SearchForm(forms.Form):
    city = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Pokhara, Lakeside..."}),
    )
    hotel = forms.CharField(
        max_length=150,
        required=False,
        label="Property name",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Hotel or homestay name"}),
    )
    check_in = forms.DateField(widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}))
    check_out = forms.DateField(widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}))
    guests = forms.IntegerField(min_value=1, max_value=20, initial=2, widget=forms.NumberInput(attrs={"class": "form-control"}))

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get("check_in")
        check_out = cleaned_data.get("check_out")
        if check_in and check_out:
            try:
                validate_dates(check_in, check_out)
            except ValidationError as error:
                self.add_error("check_out", error)
        return cleaned_data


class BookingForm(forms.Form):
    check_in = forms.DateField(widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}))
    check_out = forms.DateField(widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}))
    adults = forms.IntegerField(min_value=1, initial=2, widget=forms.NumberInput(attrs={"class": "form-control"}))
    children = forms.IntegerField(min_value=0, initial=0, widget=forms.NumberInput(attrs={"class": "form-control"}))
    special_requests = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )
    first_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control"}))
    phone = forms.CharField(max_length=30, widget=forms.TextInput(attrs={"class": "form-control"}))

    def __init__(self, *args, room=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.room = room

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get("check_in")
        check_out = cleaned_data.get("check_out")
        if check_in and check_out and self.room:
            if self.room.status != Room.Status.AVAILABLE or not self.room.is_active:
                raise ValidationError("This room is not available")
            if overlapping_bookings(self.room, check_in, check_out).exists():
                raise ValidationError("This room is already booked for the selected dates")
        return cleaned_data
