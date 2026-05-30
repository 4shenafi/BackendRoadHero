"""
Meta & Reference Data views.
No authentication required — used to populate dropdowns dynamically.
"""

from rest_framework import serializers, generics
from rest_framework.permissions import AllowAny

from apps.users.models import CarMake, VehicleModel
from apps.services.models import ServiceCategory


# ──────────────────── Serializers ────────────────────


class VehicleMakeSerializer(serializers.ModelSerializer):
    class Meta:
        model = CarMake
        fields = ["id", "name"]


class VehicleModelSerializer(serializers.ModelSerializer):
    make_id = serializers.IntegerField(source="make.id", read_only=True)

    class Meta:
        model = VehicleModel
        fields = ["id", "make_id", "name"]


class ServiceTypeSerializer(serializers.ModelSerializer):
    icon_url = serializers.SerializerMethodField()

    class Meta:
        model = ServiceCategory
        fields = ["id", "name", "icon_url"]

    def get_icon_url(self, obj):
        if obj.icon:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.icon.url)
            return obj.icon.url
        return ""


# ──────────────────── Views ────────────────────


class VehicleMakeListView(generics.ListAPIView):
    """GET /meta/vehicle-makes — List all active vehicle makes."""

    serializer_class = VehicleMakeSerializer
    permission_classes = [AllowAny]
    queryset = CarMake.objects.filter(is_active=True)
    pagination_class = None


class VehicleModelListView(generics.ListAPIView):
    """GET /meta/vehicle-makes/{make_id}/models — List models for a make."""

    serializer_class = VehicleModelSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return VehicleModel.objects.filter(make_id=self.kwargs["make_id"])


class ServiceTypeListView(generics.ListAPIView):
    """GET /meta/service-types — List all active service categories."""

    serializer_class = ServiceTypeSerializer
    permission_classes = [AllowAny]
    queryset = ServiceCategory.objects.filter(is_active=True)
    pagination_class = None
