from django.core.management.utils import get_random_secret_key
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role, User
from apps.properties.models import Hotel

TEST_SECRET = get_random_secret_key()


class AccountsTests(TestCase):
    def test_registration_always_creates_customer(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "guest",
                "email": "guest@example.com",
                "first_name": "Guest",
                "last_name": "User",
                "phone": "9800000000",
                "password1": TEST_SECRET,
                "password2": TEST_SECRET,
                "role": Role.ADMIN,
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email="guest@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)

    def test_login_with_email(self):
        User.objects.create_user(email="user@example.com", password=TEST_SECRET)
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "user@example.com", "password": TEST_SECRET},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(int(self.client.session["_auth_user_id"]), User.objects.get(email="user@example.com").pk)

    def test_receptionist_cannot_create_hotel(self):
        staff = User.objects.create_user(
            email="staff@example.com", password=TEST_SECRET, role=Role.RECEPTIONIST
        )
        self.client.force_login(staff)
        response = self.client.get(reverse("properties:hotel_create"))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Hotel.objects.exists())


class AuthPageTests(TestCase):
    def test_login_page_uses_styled_auth_layout(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/login.html")
        self.assertTemplateUsed(response, "accounts/auth_base.html")
        self.assertContains(response, "Welcome back")
        self.assertContains(response, "Need demo access?")
        self.assertContains(response, "Fewa Lake")

    def test_register_page_uses_styled_auth_layout(self):
        response = self.client.get(reverse("accounts:register"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/register.html")
        self.assertTemplateUsed(response, "accounts/auth_base.html")
        self.assertContains(response, "Create your account")
        self.assertContains(response, "Registering as a customer")
        self.assertContains(response, "auth-form")
