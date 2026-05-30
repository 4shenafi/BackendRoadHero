"""
Custom authentication backend for phone number login.
"""

from django.contrib.auth.backends import ModelBackend

from apps.users.models import User


class PhoneNumberBackend(ModelBackend):
    """Authenticate using phone_number instead of username."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        phone_number = username or kwargs.get("phone_number")
        if not phone_number:
            return None

        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
