"""
Signals for the users app.
Automatically creates profile when a User is created.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User, DriverProfile, ProviderProfile


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create the appropriate profile based on user role."""
    if not created:
        return

    if instance.role == User.Role.DRIVER:
        DriverProfile.objects.get_or_create(user=instance)
    elif instance.role == User.Role.SERVICE_PROVIDER:
        ProviderProfile.objects.get_or_create(user=instance)
