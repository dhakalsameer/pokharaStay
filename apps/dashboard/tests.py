from django.test import TestCase
from django.urls import reverse

from apps.bookings.views import default_dates


class LandingPageTests(TestCase):
    def test_landing_page_is_public_and_pokhara_specific(self):
        response = self.client.get(reverse("landing"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "landing.html")
        self.assertContains(response, "Fewa Lake")
        self.assertContains(response, "Lakeside")
        self.assertContains(response, reverse("bookings:search"))
        self.assertNotContains(response, "/api/docs/")
        self.assertContains(response, 'name="check_in"')
        self.assertContains(response, 'name="check_out"')

    def test_landing_page_supplies_default_search_dates(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["dates"], default_dates())

    def test_room_search_is_public(self):
        response = self.client.get(reverse("bookings:search"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "bookings/search.html")
