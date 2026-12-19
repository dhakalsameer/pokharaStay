import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Admin"
    OWNER = "owner", "Hotel Owner"
    RECEPTIONIST = "receptionist", "Receptionist"
    CUSTOMER = "customer", "Customer"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        if not extra_fields.get("username"):
            base = email.split("@")[0][:140]
            username = base
            while self.model.objects.filter(username=username).exists():
                username = f"{base}-{uuid.uuid4().hex[:8]}"
            extra_fields["username"] = username
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("role") != Role.ADMIN:
            raise ValueError("Superuser must have the admin role")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    email = models.EmailField("email address", unique=True)
    phone = models.CharField(max_length=20, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.get_full_name() or self.email} ({self.get_role_display()})"

    @property
    def is_admin(self):
        return self.role == Role.ADMIN or self.is_superuser

    @property
    def is_owner(self):
        return self.role == Role.OWNER

    @property
    def is_receptionist(self):
        return self.role == Role.RECEPTIONIST

    @property
    def is_customer(self):
        return self.role == Role.CUSTOMER

    @property
    def is_property_user(self):
        return self.is_owner or self.is_receptionist or self.is_admin
