"""
Shared validators for the RoadHero platform.
"""

from django.conf import settings
from rest_framework import serializers


def validate_ethiopia_coordinates(latitude, longitude):
    """
    Validate that coordinates fall within Ethiopia's bounding box.
    Raises ValidationError if outside bounds.
    """
    bounds = settings.ETHIOPIA_BOUNDS
    if not (bounds["MIN_LAT"] <= latitude <= bounds["MAX_LAT"]):
        raise serializers.ValidationError(
            f"Latitude {latitude} is outside Ethiopia's boundaries "
            f"({bounds['MIN_LAT']}° to {bounds['MAX_LAT']}°)."
        )
    if not (bounds["MIN_LNG"] <= longitude <= bounds["MAX_LNG"]):
        raise serializers.ValidationError(
            f"Longitude {longitude} is outside Ethiopia's boundaries "
            f"({bounds['MIN_LNG']}° to {bounds['MAX_LNG']}°)."
        )


def validate_phone_number(value):
    """
    Validate Ethiopian phone number format.
    Accepts: +251XXXXXXXXX or 0XXXXXXXXX (9 digits after prefix).
    """
    import re

    pattern = r"^(\+251|0)[1-9]\d{8}$"
    if not re.match(pattern, value):
        raise serializers.ValidationError(
            "Enter a valid Ethiopian phone number (e.g., +251912345678 or 0912345678)."
        )
