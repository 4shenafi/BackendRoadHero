"""
WebSocket URL routing for real-time tracking.
"""

from django.urls import re_path
from apps.dispatch import consumers

websocket_urlpatterns = [
    re_path(
        r"ws/tracking/request_(?P<request_id>\d+)/$",
        consumers.TrackingConsumer.as_asgi(),
    ),
]
