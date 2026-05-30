"""
Utilities URL routes (S3 upload, etc.).
"""

from django.urls import path
from apps.driver import views

app_name = "driver_utils"

urlpatterns = [
    path("upload-url", views.PresignedUploadURLView.as_view(), name="upload-url"),
    path("upload", views.DirectUploadView.as_view(), name="upload"),
]
