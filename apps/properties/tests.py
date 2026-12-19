from django.core.management.utils import get_random_secret_key
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role, User
from apps.properties.models import Hotel

TEST_SECRET = get_random_secret_key()


class PropertyPermissionTests(TestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            email="a@example.com", password=TEST_SECRET, role=Role.OWNER
        )
        self.owner_b = User.objects.create_user(
            email="b@example.com", password=TEST_SECRET, role=Role.OWNER
        )
        self.hotel_a = Hotel.objects.create(
            owner=self.owner_a,
            name="Lakeside Stay",
            property_type=Hotel.PropertyType.HOTEL,
            address="Lakeside, Pokhara",
        )

    def test_owner_can_create_own_hotel(self):
        self.client.force_login(self.owner_a)
        response = self.client.post(
            reverse("properties:hotel_create"),
            {
                "owner": self.owner_b.pk,
                "name": "New Stay",
                "property_type": "homestay",
                "address": "Fewa Lake",
                "city": "Pokhara",
            },
        )
        self.assertEqual(response.status_code, 302)
        hotel = Hotel.objects.get(name="New Stay")
        self.assertEqual(hotel.owner, self.owner_a)

    def test_owner_cannot_edit_another_owners_hotel(self):
        self.client.force_login(self.owner_b)
        response = self.client.get(reverse("properties:hotel_update", args=[self.hotel_a.pk]))
        self.assertEqual(response.status_code, 404)

    def test_customer_sees_only_active_hotels(self):
        customer = User.objects.create_user(email="c@example.com", password=TEST_SECRET)
        self.client.force_login(customer)
        self.assertContains(self.client.get(reverse("properties:hotel_list")), "Lakeside Stay")
        Hotel.objects.filter(pk=self.hotel_a.pk).update(is_active=False)
        self.assertNotContains(self.client.get(reverse("properties:hotel_list")), "Lakeside Stay")
