"""
WebSocket consumer for real-time service request tracking.
"""

import json
import logging

from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import TokenError

logger = logging.getLogger(__name__)


class TrackingConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket consumer for tracking a service request.

    Once a ServiceRequest is CONNECTED (accepted), both the Driver and
    Provider join a unique room. The Provider pushes GPS coordinates
    every 5-10 seconds, and the backend broadcasts them to the Driver.
    
    Authentication: JWT token must be provided as query parameter: ?token=eyJ...
    """

    async def authenticate_jwt(self, token):
        """Validate JWT token and return user info."""
        try:
            access_token = AccessToken(token)
            user_id = access_token.get("user_id")
            return {"user_id": user_id, "valid": True}
        except TokenError as e:
            logger.warning(f"JWT validation failed: {e}")
            return {"valid": False}
        except Exception as e:
            logger.error(f"JWT validation error: {e}")
            return {"valid": False}

    @database_sync_to_async
    def get_request_participants(self, request_id):
        """Get driver and provider IDs for a service request."""
        from apps.services.models import ServiceRequest
        try:
            sr = ServiceRequest.objects.get(pk=request_id)
            return {
                "driver_id": sr.driver_id,
                "provider_id": sr.provider_id,
                "technician_id": sr.technician.user_id if sr.technician else None,
            }
        except ServiceRequest.DoesNotExist:
            return None

    async def connect(self):
        self.request_id = self.scope["url_route"]["kwargs"]["request_id"]
        self.room_group_name = f"tracking_{self.request_id}"
        
        # Extract JWT token from query string
        query_string = self.scope.get("query_string", b"").decode()
        token = None
        for param in query_string.split("&"):
            if param.startswith("token="):
                token = param.split("=")[1]
                break
        
        # Validate JWT
        if not token:
            logger.warning(f"WebSocket connection rejected: no token provided for request {self.request_id}")
            await self.close(code=4001)
            return
        
        auth_result = await self.authenticate_jwt(token)
        if not auth_result.get("valid"):
            logger.warning(f"WebSocket connection rejected: invalid token for request {self.request_id}")
            await self.close(code=4001)
            return
        
        # Get request participants
        participants = await self.get_request_participants(self.request_id)
        if not participants:
            logger.warning(f"WebSocket connection rejected: request {self.request_id} not found")
            await self.close(code=4004)
            return
        
        # Verify user is a participant (driver, provider, or assigned technician)
        user_id = auth_result.get("user_id")
        allowed_users = [
            participants.get("driver_id"),
            participants.get("provider_id"),
            participants.get("technician_id"),
        ]
        
        if user_id not in allowed_users:
            logger.warning(f"WebSocket connection rejected: user {user_id} not authorized for request {self.request_id}")
            await self.close(code=4003)
            return
        
        self.user_id = user_id

        # Join the tracking room
        await self.channel_layer.group_add(
            self.room_group_name, self.channel_name
        )
        await self.accept()

        logger.info(
            f"WebSocket connected: request={self.request_id}, user={self.user_id}, "
            f"channel={self.channel_name}"
        )

    async def disconnect(self, close_code):
        # Leave the tracking room
        await self.channel_layer.group_discard(
            self.room_group_name, self.channel_name
        )
        logger.info(
            f"WebSocket disconnected: request={self.request_id}, "
            f"code={close_code}"
        )

    async def receive_json(self, content, **kwargs):
        """
        Handle incoming location updates from Provider.
        Expected payload:
        {
            "type": "location_update",
            "latitude": 9.0192,
            "longitude": 38.7525,
            "heading": 180.0,
            "speed": 25.5
        }
        """
        msg_type = content.get("type")

        if msg_type == "location_update":
            # Broadcast location to everyone in the room
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "broadcast_location",
                    "latitude": content.get("latitude"),
                    "longitude": content.get("longitude"),
                    "heading": content.get("heading"),
                    "speed": content.get("speed"),
                    "sender_channel": self.channel_name,
                },
            )
        elif msg_type == "status_update":
            # Broadcast status changes
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "broadcast_status",
                    "status": content.get("status"),
                    "sender_channel": self.channel_name,
                },
            )

    async def broadcast_location(self, event):
        """Send location data to the WebSocket client (except the sender)."""
        if self.channel_name != event.get("sender_channel"):
            await self.send_json(
                {
                    "type": "location_update",
                    "latitude": event["latitude"],
                    "longitude": event["longitude"],
                    "heading": event.get("heading"),
                    "speed": event.get("speed"),
                }
            )

    async def broadcast_status(self, event):
        """Send status updates to all clients in the room."""
        await self.send_json(
            {
                "type": "status_update",
                "status": event["status"],
            }
        )
