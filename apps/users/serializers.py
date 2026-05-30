"""
Serializers for authentication and user profiles.
"""

from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.validators import validate_phone_number
from .models import User, CarMake, DriverProfile, ProviderProfile, OTPCode


# ──────────────────────────────── Auth ────────────────────────────────


class RegisterSerializer(serializers.Serializer):
    """
    Unified registration serializer for both Drivers and Providers.
    The `role` field determines which extra fields are required.
    """

    # Common fields
    phone_number = serializers.CharField(max_length=15, validators=[validate_phone_number])
    full_name = serializers.CharField(max_length=255)
    password = serializers.CharField(min_length=8, write_only=True)
    role = serializers.ChoiceField(choices=User.Role.choices)
    language = serializers.ChoiceField(
        choices=User.Language.choices, default="EN", required=False,
    )

    # Driver-specific
    car_make_id = serializers.IntegerField(required=False)
    car_model = serializers.CharField(max_length=100, required=False, default="")
    plate_number = serializers.CharField(max_length=20, required=False, default="")

    # Provider-specific
    business_name = serializers.CharField(max_length=255, required=False, default="")
    service_category_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of ServiceCategory IDs this provider offers.",
    )

    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("A user with this phone number already exists.")
        return value

    def validate(self, attrs):
        role = attrs.get("role")

        if role == User.Role.DRIVER:
            if not attrs.get("car_make_id"):
                raise serializers.ValidationError({"car_make_id": "Required for drivers."})
            if not attrs.get("plate_number"):
                raise serializers.ValidationError({"plate_number": "Required for drivers."})

        if role == User.Role.SERVICE_PROVIDER:
            if not attrs.get("business_name"):
                raise serializers.ValidationError({"business_name": "Required for service providers."})

        return attrs

    def create(self, validated_data):
        # Extract profile-specific fields
        car_make_id = validated_data.pop("car_make_id", None)
        car_model = validated_data.pop("car_model", "")
        plate_number = validated_data.pop("plate_number", "")
        business_name = validated_data.pop("business_name", "")
        service_category_ids = validated_data.pop("service_category_ids", [])

        # Create user (signal auto-creates profile)
        user = User.objects.create_user(
            phone_number=validated_data["phone_number"],
            full_name=validated_data["full_name"],
            role=validated_data["role"],
            password=validated_data["password"],
            language=validated_data.get("language", "EN"),
        )

        # Update driver profile
        if user.is_driver and hasattr(user, "driver_profile"):
            profile = user.driver_profile
            if car_make_id:
                try:
                    profile.car_make = CarMake.objects.get(id=car_make_id)
                except CarMake.DoesNotExist:
                    pass
            profile.car_model = car_model
            profile.plate_number = plate_number
            profile.save()

        # Update provider profile
        if user.is_provider and hasattr(user, "provider_profile"):
            profile = user.provider_profile
            profile.business_name = business_name
            profile.save()
            # Set service categories (M2M)
            if service_category_ids:
                from apps.services.models import ServiceCategory
                categories = ServiceCategory.objects.filter(id__in=service_category_ids)
                profile.service_categories.set(categories)

        return user


class LoginSerializer(serializers.Serializer):
    """Phone + password login → returns JWT tokens."""

    phone_number = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(
            username=attrs["phone_number"],
            password=attrs["password"],
        )
        if not user:
            raise serializers.ValidationError("Invalid phone number or password.")
        if not user.is_active:
            raise serializers.ValidationError("Account is deactivated.")

        attrs["user"] = user
        return attrs


class OTPRequestSerializer(serializers.Serializer):
    """Request an OTP code for a phone number."""

    phone_number = serializers.CharField(max_length=15, validators=[validate_phone_number])
    purpose = serializers.ChoiceField(choices=OTPCode.Purpose.choices)


class OTPVerifySerializer(serializers.Serializer):
    """Verify an OTP code."""

    phone_number = serializers.CharField(max_length=15)
    code = serializers.CharField(max_length=6)
    purpose = serializers.ChoiceField(choices=OTPCode.Purpose.choices)


class PasswordResetRequestSerializer(serializers.Serializer):
    """Request a password reset OTP."""

    phone_number = serializers.CharField(max_length=15, validators=[validate_phone_number])


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Reset password with OTP verification."""

    phone_number = serializers.CharField(max_length=15)
    code = serializers.CharField(max_length=6)
    new_password = serializers.CharField(min_length=8, write_only=True)


class TokenResponseSerializer(serializers.Serializer):
    """Response format for JWT tokens."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    user = serializers.SerializerMethodField()

    def get_user(self, obj):
        return UserMinimalSerializer(obj["user"]).data


# ──────────────────────────────── Users ────────────────────────────────


class UserMinimalSerializer(serializers.ModelSerializer):
    """Minimal user info for token responses and listings."""

    class Meta:
        model = User
        fields = ["id", "phone_number", "full_name", "role", "is_verified", "language"]
        read_only_fields = fields


class CarMakeSerializer(serializers.ModelSerializer):
    """Car make for registration dropdown."""

    class Meta:
        model = CarMake
        fields = ["id", "name", "logo"]


class DriverProfileSerializer(serializers.ModelSerializer):
    """Driver profile with nested car make info."""

    car_make = CarMakeSerializer(read_only=True)
    car_make_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = DriverProfile
        fields = [
            "car_make", "car_make_id", "car_model", "plate_number",
            "emergency_contact", "last_inspection_date",
            "rating_avg", "rating_count",
        ]
        read_only_fields = ["rating_avg", "rating_count"]


class ServiceCategoryBriefSerializer(serializers.Serializer):
    """Brief service category for nesting in provider profiles."""
    id = serializers.IntegerField()
    name = serializers.CharField()


class ProviderProfileSerializer(serializers.ModelSerializer):
    """Provider profile with all fields."""

    latitude = serializers.FloatField(write_only=True, required=False)
    longitude = serializers.FloatField(write_only=True, required=False)
    service_categories = ServiceCategoryBriefSerializer(many=True, read_only=True)
    service_category_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        help_text="List of ServiceCategory IDs to set.",
    )

    class Meta:
        model = ProviderProfile
        fields = [
            "business_name", "service_categories", "service_category_ids",
            "service_specializations",
            "address", "business_license_url", "tin_certificate_url", "owner_id_url",
            "verification_status", "is_online", "coverage_radius_km",
            "working_hours", "rating_avg", "rating_count",
            "subscription_status", "subscription_end_date",
            "service_bay_count", "staff_count",
            "email_notifications",
            "latitude", "longitude",
        ]
        read_only_fields = [
            "verification_status", "rating_avg", "rating_count",
            "subscription_status", "subscription_end_date",
        ]

    def update(self, instance, validated_data):
        lat = validated_data.pop("latitude", None)
        lng = validated_data.pop("longitude", None)
        category_ids = validated_data.pop("service_category_ids", None)

        if lat is not None and lng is not None:
            from django.contrib.gis.geos import Point
            from apps.core.validators import validate_ethiopia_coordinates
            validate_ethiopia_coordinates(lat, lng)
            instance.location = Point(lng, lat, srid=4326)

        instance = super().update(instance, validated_data)

        # Update M2M service categories
        if category_ids is not None:
            from apps.services.models import ServiceCategory
            categories = ServiceCategory.objects.filter(id__in=category_ids)
            instance.service_categories.set(categories)

        return instance


class ProfileSerializer(serializers.ModelSerializer):
    """
    Full profile serializer — dynamically includes driver or provider profile
    based on the user's role.
    """

    driver_profile = DriverProfileSerializer(required=False)
    provider_profile = ProviderProfileSerializer(required=False)
    vehicles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "phone_number", "full_name", "role", "language",
            "is_verified", "driver_profile", "provider_profile", "vehicles",
        ]
        read_only_fields = ["id", "phone_number", "role", "is_verified"]

    def get_vehicles(self, obj):
        if not obj.is_driver:
            return []
        try:
            from apps.driver.views import VehicleSerializer
            vehicles = obj.vehicles.select_related("make", "model")
            return VehicleSerializer(vehicles, many=True).data
        except Exception:
            return []

    def update(self, instance, validated_data):
        # Handle nested profile updates
        driver_data = validated_data.pop("driver_profile", None)
        provider_data = validated_data.pop("provider_profile", None)

        # Update user fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update profile
        if driver_data and hasattr(instance, "driver_profile"):
            profile = instance.driver_profile
            car_make_id = driver_data.pop("car_make_id", None)
            if car_make_id:
                try:
                    profile.car_make = CarMake.objects.get(id=car_make_id)
                except CarMake.DoesNotExist:
                    pass
            for attr, value in driver_data.items():
                setattr(profile, attr, value)
            profile.save()

        if provider_data and hasattr(instance, "provider_profile"):
            serializer = ProviderProfileSerializer(
                instance.provider_profile, data=provider_data, partial=True,
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()

        return instance


class ProviderPublicSerializer(serializers.ModelSerializer):
    """Public provider profile visible to drivers — for provider detail view."""

    provider_profile = ProviderProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "full_name", "phone_number", "provider_profile"]
        read_only_fields = fields
