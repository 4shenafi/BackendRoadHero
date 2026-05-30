"""
Serializers and views for the inventory app.
"""

from rest_framework import serializers, generics
from rest_framework.permissions import IsAuthenticated

from apps.core.permissions import IsProvider
from .models import SparePartCategory, SparePart


# ──────────────────── Serializers ────────────────────


class SparePartCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SparePartCategory
        fields = ["id", "name", "description"]


class SparePartSerializer(serializers.ModelSerializer):
    category = SparePartCategorySerializer(read_only=True)
    category_id = serializers.IntegerField(write_only=True, required=False)
    is_available = serializers.BooleanField(read_only=True)
    provider_name = serializers.CharField(source="provider.full_name", read_only=True)

    class Meta:
        model = SparePart
        fields = [
            "id", "provider_name", "category", "category_id",
            "name", "price", "quantity", "description",
            "is_available", "created_at",
        ]
        read_only_fields = ["id", "provider_name", "is_available", "created_at"]


# ──────────────────── Views ────────────────────


class SparePartCategoryListView(generics.ListAPIView):
    """List all spare part categories."""

    serializer_class = SparePartCategorySerializer
    permission_classes = [IsAuthenticated]
    queryset = SparePartCategory.objects.all()
    pagination_class = None


class SparePartListCreateView(generics.ListCreateAPIView):
    """
    GET: List spare parts (filterable by category, provider).
    POST: Add a spare part (providers only).
    """

    serializer_class = SparePartSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["category", "provider"]
    search_fields = ["name", "description"]

    def get_queryset(self):
        qs = SparePart.objects.select_related("category", "provider").all()

        # Filter by provider ID
        provider_id = self.request.query_params.get("provider_id")
        if provider_id:
            qs = qs.filter(provider_id=provider_id)

        # Show only available parts for non-owners
        if not self.request.user.is_provider:
            qs = qs.filter(quantity__gt=0)

        return qs

    def perform_create(self, serializer):
        serializer.save(provider=self.request.user)

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsProvider()]
        return [IsAuthenticated()]


class SparePartDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Update or delete a spare part (owner only for write)."""

    serializer_class = SparePartSerializer

    def get_queryset(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return SparePart.objects.filter(provider=self.request.user)
        return SparePart.objects.all()

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [IsAuthenticated(), IsProvider()]
        return [IsAuthenticated()]
