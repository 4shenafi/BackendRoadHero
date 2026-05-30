"""
Support & dispute thread URL routes for provider side.
"""
from django.urls import path
from apps.provider import views

app_name = "provider_support"

urlpatterns = [
    path("threads", views.SupportThreadListCreateView.as_view(), name="thread-list-create"),
    path("threads/<int:thread_id>/messages", views.SupportMessageListCreateView.as_view(), name="thread-messages"),
    path("threads/<int:thread_id>/resolve", views.SupportThreadResolveView.as_view(), name="thread-resolve"),
]
