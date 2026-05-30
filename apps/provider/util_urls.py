from django.urls import path
from apps.provider import views

app_name = "provider_utils"

urlpatterns = [
    path("upload-url", views.ProviderUploadURLView.as_view(), name="upload-url"),
    path("upload", views.ProviderDirectUploadView.as_view(), name="upload"),
]
