"""
Serializers for the services app.
"""

from rest_framework import serializers

from apps.users.serializers import UserMinimalSerializer, ProviderPublicSerializer
from .models import (
    ServiceCategory,
    ServiceRequest,
    Appointment,
    Review,
    FavoriteProvider,
    CommonIssuePrice,
)


class ServiceCategorySerializer(serializers.ModelSerializer):
    icon_url = serializers.CharField(read_only=True)

    class Meta:
        model = ServiceCategory
        fields = ["id", "name", "description", "icon", "icon_url", "is_active"]


class ServiceRequestCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a new service request."""

    latitude = serializers.FloatField(write_only=True, required=False)
    longitude = serializers.FloatField(write_only=True, required=False)

    class Meta:
        model = ServiceRequest
        fields = [
            "category", "is_scheduled", "description", "image",
            "latitude", "longitude", "incident_address",
            "idempotency_key",
        ]

    def validate(self, attrs):
        lat = attrs.get("latitude")
        lng = attrs.get("longitude")
        if lat is not None and lng is not None:
            from apps.core.validators import validate_ethiopia_coordinates
            validate_ethiopia_coordinates(lat, lng)
        return attrs

    def create(self, validated_data):
        lat = validated_data.pop("latitude", None)
        lng = validated_data.pop("longitude", None)

        request = ServiceRequest(**validated_data)
        request.driver = self.context["request"].user

        if lat is not None and lng is not None:
            from django.contrib.gis.geos import Point
            request.incident_location = Point(lng, lat, srid=4326)

        request.full_clean()
        request.save()
        return request


class ServiceRequestSerializer(serializers.ModelSerializer):
    """Full service request serializer for detail/list views."""

    driver = UserMinimalSerializer(read_only=True)
    provider = ProviderPublicSerializer(read_only=True)
    category = ServiceCategorySerializer(read_only=True)
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRequest
        fields = [
            "id", "driver", "provider", "category",
            "status", "is_scheduled", "description", "image",
            "incident_address", "idempotency_key",
            "created_at", "accepted_at", "arrived_at",
            "completed_at", "cancelled_at", "cancellation_reason",
            "has_review",
        ]
        read_only_fields = fields

    def get_has_review(self, obj):
        return hasattr(obj, "review")


class NearbyProviderSerializer(serializers.Serializer):
    """Query parameters for nearby provider search."""

    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    category_id = serializers.IntegerField(required=False)
    radius_km = serializers.FloatField(default=10.0, required=False)


class AppointmentSerializer(serializers.ModelSerializer):
    """Appointment serializer."""

    driver = UserMinimalSerializer(read_only=True)
    garage = UserMinimalSerializer(read_only=True)
    garage_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id", "driver", "garage", "garage_id", "service_type",
            "scheduled_date", "status", "notes", "rejection_reason",
            "created_at",
        ]
        read_only_fields = ["id", "driver", "garage", "status", "rejection_reason", "created_at"]

    def create(self, validated_data):
        garage_id = validated_data.pop("garage_id")
        from apps.users.models import User
        try:
            garage = User.objects.get(id=garage_id, role=User.Role.SERVICE_PROVIDER)
        except User.DoesNotExist:
            raise serializers.ValidationError({"garage_id": "Garage not found."})

        appointment = Appointment(
            driver=self.context["request"].user,
            garage=garage,
            **validated_data,
        )
        appointment.full_clean()
        appointment.save()
        return appointment


class ReviewSerializer(serializers.ModelSerializer):
    """Review serializer for creating and viewing reviews."""

    driver = UserMinimalSerializer(read_only=True)

    class Meta:
        model = Review
        fields = ["id", "driver", "rating", "comment", "created_at"]
        read_only_fields = ["id", "driver", "created_at"]


class FavoriteProviderSerializer(serializers.ModelSerializer):
    """Favorite provider serializer."""

    provider = UserMinimalSerializer(read_only=True)
    provider_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = FavoriteProvider
        fields = ["id", "provider", "provider_id", "order", "created_at"]
        read_only_fields = ["id", "provider", "created_at"]

    def create(self, validated_data):
        provider_id = validated_data.pop("provider_id")
        from apps.users.models import User
        try:
            provider = User.objects.get(
                id=provider_id,
                role=User.Role.SERVICE_PROVIDER,
            )
        except User.DoesNotExist:
            raise serializers.ValidationError({"provider_id": "Provider not found."})

        return FavoriteProvider.objects.create(
            driver=self.context["request"].user,
            provider=provider,
            **validated_data,
        )


class CommonIssuePriceSerializer(serializers.ModelSerializer):
    """Common issue price serializer."""

    class Meta:
        model = CommonIssuePrice
        fields = ["id", "issue_name", "price", "description"]
