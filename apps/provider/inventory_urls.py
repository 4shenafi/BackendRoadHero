from django.urls import path
from apps.provider import views
app_name = "provider_inventory"
urlpatterns = [
    path("", views.InventoryListCreateView.as_view(), name="inventory-list-create"),
    path("<int:pk>", views.InventoryUpdateView.as_view(), name="inventory-update"),
    path("<int:pk>/deduct", views.InventoryDeductView.as_view(), name="inventory-deduct"),
]
