"""
Custom user manager for phone-based authentication.
"""

from django.contrib.auth.models import BaseUserManager


class UserManager(BaseUserManager):
    """Manager for the custom User model using phone_number as identifier."""

    def create_user(self, phone_number, full_name, role, password=None, **extra_fields):
        """Create and return a regular user."""
        if not phone_number:
            raise ValueError("Phone number is required.")
        if not full_name:
            raise ValueError("Full name is required.")
        if not role:
            raise ValueError("Role is required.")

        user = self.model(
            phone_number=phone_number,
            full_name=full_name,
            role=role,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, full_name, role="ADMIN", password=None, **extra_fields):
        """Create and return an admin / superuser."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_verified", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(phone_number, full_name, role, password, **extra_fields)
