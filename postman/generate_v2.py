#!/usr/bin/env python3
"""
RoadHero Postman Collection Generator v2.0
Generates a complete, production-grade Postman collection synchronized
with the current backend implementation.
"""
import json
import uuid
from datetime import datetime

COLLECTION_ID = str(uuid.uuid4())
BASE_VAR = "{{base_url}}"


# ─── Helpers ──────────────────────────────────────────────────────

def make_header(key, value):
    return {"key": key, "value": value, "type": "text"}


AUTH_HEADER = make_header("Authorization", "Bearer {{access_token}}")
PROVIDER_AUTH = make_header("Authorization", "Bearer {{provider_access_token}}")
TECH_AUTH = make_header("Authorization", "Bearer {{tech_access_token}}")
JSON_HEADER = make_header("Content-Type", "application/json")


def url(path_str):
    """Build Postman URL object from a path like /api/v1/driver/auth/register"""
    parts = [p for p in path_str.strip("/").split("/") if p]
    raw = f"{BASE_VAR}/{'/'.join(parts)}"
    host = ["{{base_url}}"]
    return {"raw": raw, "host": host, "path": parts}


def request_obj(method, path, headers=None, body=None, description=""):
    req = {"method": method, "header": headers or [], "url": url(path)}
    if description:
        req["description"] = description
    if body is not None:
        req["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=2),
            "options": {"raw": {"language": "json"}},
        }
    return req


def item(name, method, path, headers=None, body=None, description="",
         pre_script=None, post_script=None, query_params=None):
    """Create a single Postman request item."""
    req = request_obj(method, path, headers, body, description)
    if query_params:
        req["url"]["query"] = [
            {"key": k, "value": str(v)} for k, v in query_params.items()
        ]
    result = {"name": name, "request": req, "response": []}
    events = []
    if pre_script:
        events.append({
            "listen": "prerequest",
            "script": {"type": "text/javascript", "exec": pre_script if isinstance(pre_script, list) else [pre_script]},
        })
    if post_script:
        events.append({
            "listen": "test",
            "script": {"type": "text/javascript", "exec": post_script if isinstance(post_script, list) else [post_script]},
        })
    if events:
        result["event"] = events
    return result


def folder(name, items, description=""):
    f = {"name": name, "item": items}
    if description:
        f["description"] = description
    return f


# ─── Save-token scripts ──────────────────────────────────────────

SAVE_DRIVER_TOKENS = [
    "var res = pm.response.json();",
    "if (res.data && res.data.token) {",
    "    pm.environment.set('access_token', res.data.token);",
    "}",
    "if (res.data && res.data.refresh) {",
    "    pm.environment.set('refresh_token', res.data.refresh);",
    "}",
    "if (res.data && res.data.user && res.data.user.id) {",
    "    pm.environment.set('driver_id', res.data.user.id);",
    "}",
    "pm.test('Status is 2xx', function() { pm.response.to.have.status(200); });",
]

SAVE_PROVIDER_TOKENS = [
    "var res = pm.response.json();",
    "if (res.data && res.data.token) {",
    "    pm.environment.set('provider_access_token', res.data.token);",
    "}",
    "if (res.data && res.data.refresh) {",
    "    pm.environment.set('provider_refresh_token', res.data.refresh);",
    "}",
    "if (res.data && res.data.user && res.data.user.id) {",
    "    pm.environment.set('provider_id', res.data.user.id);",
    "}",
    "pm.test('Status is 2xx', function() { pm.response.to.have.status(200); });",
]

SAVE_TECH_TOKENS = [
    "var res = pm.response.json();",
    "if (res.data && res.data.token) {",
    "    pm.environment.set('tech_access_token', res.data.token);",
    "}",
    "if (res.data && res.data.refresh) {",
    "    pm.environment.set('tech_refresh_token', res.data.refresh);",
    "}",
    "if (res.data && res.data.technician && res.data.technician.id) {",
    "    pm.environment.set('technician_id', res.data.technician.id);",
    "}",
    "pm.test('Status is 2xx', function() { pm.response.to.have.status(200); });",
]

SAVE_ID = lambda var_name, path="id": [
    "var res = pm.response.json();",
    f"if (res.data && res.data.{path}) {{",
    f"    pm.environment.set('{var_name}', res.data.{path});",
    "}",
    "pm.test('Status is 2xx', function() { pm.response.to.have.status(200); });",
]

STATUS_OK = ["pm.test('Status is 2xx', function() { pm.response.to.have.status(200); });"]
STATUS_201 = ["pm.test('Status is 201', function() { pm.response.to.have.status(201); });"]


# ═══════════════════════════════════════════════════════════════════
# DRIVER APP
# ═══════════════════════════════════════════════════════════════════

def driver_meta():
    return folder("01 — Meta & Reference Data", [
        item("Driver - List Vehicle Makes", "GET",
             "/api/v1/driver/meta/vehicle-makes",
             headers=[AUTH_HEADER],
             description="Fetch all vehicle makes for dropdown population."),
        item("Driver - List Models by Make", "GET",
             "/api/v1/driver/meta/vehicle-makes/{{make_id}}/models",
             headers=[AUTH_HEADER],
             description="Fetch vehicle models for a specific make."),
        item("Driver - List Service Types", "GET",
             "/api/v1/driver/meta/service-types",
             headers=[AUTH_HEADER],
             description="Fetch all active service categories."),
    ], "Reference data for populating dropdowns and selectors in the driver app.")


def driver_auth():
    return folder("02 — Authentication", [
        item("Driver - Register Account", "POST",
             "/api/v1/driver/auth/register",
             headers=[JSON_HEADER],
             body={
                 "phone_number": "+251912345678",
                 "full_name": "Abebe Kebede",
                 "password": "SecurePass123!",
                 "vehicle": {
                     "make_id": 1,
                     "model_id": 1,
                     "plate_number": "AA-3-12345",
                 },
             },
             description="Step 1: Register a new driver. Sends OTP to phone.",
             post_script=[
                 "var res = pm.response.json();",
                 "if (res.data && res.data.debug_code) {",
                 "    pm.environment.set('otp_code', res.data.debug_code);",
                 "}",
                 "pm.test('Status is 200', function() { pm.response.to.have.status(200); });",
             ]),

        item("Driver - Verify OTP", "POST",
             "/api/v1/driver/auth/verify-otp",
             headers=[JSON_HEADER],
             body={
                 "phone_number": "+251912345678",
                 "otp": "{{otp_code}}",
             },
             description="Step 2: Verify OTP to complete registration. Returns JWT tokens.",
             post_script=SAVE_DRIVER_TOKENS),

        item("Driver - Login", "POST",
             "/api/v1/driver/auth/login",
             headers=[JSON_HEADER],
             body={
                 "phone_number": "+251912345678",
                 "password": "SecurePass123!",
                 "device_token": "fcm_device_token_here",
             },
             description="Login with phone + password. Returns JWT tokens and user profile.",
             post_script=SAVE_DRIVER_TOKENS),

        item("Driver - Refresh Token", "POST",
             "/api/v1/driver/auth/token/refresh/",
             headers=[JSON_HEADER],
             body={"refresh": "{{refresh_token}}"},
             description="Refresh expired access token using refresh token.",
             post_script=[
                 "var res = pm.response.json();",
                 "if (res.access) { pm.environment.set('access_token', res.access); }",
                 "pm.test('Status is 200', function() { pm.response.to.have.status(200); });",
             ]),

        item("Driver - Logout", "POST",
             "/api/v1/driver/auth/logout",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"refresh": "{{refresh_token}}"},
             description="Blacklist JWT and clear FCM device token."),

        item("Driver - Forgot Password", "POST",
             "/api/v1/driver/auth/forgot-password",
             headers=[JSON_HEADER],
             body={"phone_number": "+251912345678"},
             description="Request password reset OTP.",
             post_script=[
                 "var res = pm.response.json();",
                 "if (res.data && res.data.debug_code) {",
                 "    pm.environment.set('otp_code', res.data.debug_code);",
                 "}",
             ]),

        item("Driver - Reset Password", "POST",
             "/api/v1/driver/auth/reset-password",
             headers=[JSON_HEADER],
             body={
                 "phone_number": "+251912345678",
                 "otp": "{{otp_code}}",
                 "new_password": "NewSecurePass456!",
             },
             description="Reset password using OTP verification."),
    ], "Driver authentication flow: Register → OTP → Login → Token management.")


def driver_profile():
    return folder("03 — Profile & Settings", [
        item("Driver - Get Profile", "GET",
             "/api/v1/driver/users/me",
             headers=[AUTH_HEADER],
             description="Retrieve driver's profile with linked vehicles."),

        item("Driver - Update Profile", "PUT",
             "/api/v1/driver/users/me",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "full_name": "Abebe Kebede",
                 "email": "abebe@email.com",
                 "profile_picture_url": "https://roadhero-bucket.s3.amazonaws.com/profiles/photo.jpg",
             },
             description="Update driver profile fields."),

        item("Driver - Get Settings", "GET",
             "/api/v1/driver/users/me/settings",
             headers=[AUTH_HEADER],
             description="Get app preferences (language, push notifications)."),

        item("Driver - Update Settings", "PATCH",
             "/api/v1/driver/users/me/settings",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"language": "AM", "push_notifications": True},
             description="Update language (EN/AM) and push notification preferences."),
    ], "Driver profile management and app settings.")


def driver_vehicles():
    return folder("04 — Vehicle Management", [
        item("Driver - List Vehicles", "GET",
             "/api/v1/driver/vehicles/",
             headers=[AUTH_HEADER],
             description="List all vehicles owned by the driver."),

        item("Driver - Add Vehicle", "POST",
             "/api/v1/driver/vehicles/",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "make_id": 1,
                 "model_id": 2,
                 "year": 2020,
                 "plate_number": "AA-3-67890",
             },
             description="Register a new vehicle.",
             post_script=SAVE_ID("vehicle_id")),

        item("Driver - Get Vehicle Detail", "GET",
             "/api/v1/driver/vehicles/{{vehicle_id}}",
             headers=[AUTH_HEADER],
             description="Get single vehicle details."),

        item("Driver - Update Vehicle", "PUT",
             "/api/v1/driver/vehicles/{{vehicle_id}}",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "make_id": 1,
                 "model_id": 3,
                 "year": 2021,
                 "plate_number": "AA-3-67890",
             },
             description="Update vehicle information."),

        item("Driver - Delete Vehicle", "DELETE",
             "/api/v1/driver/vehicles/{{vehicle_id}}",
             headers=[AUTH_HEADER],
             description="Remove a vehicle from the driver's garage."),
    ], "Manage the driver's vehicles: add, edit, view, and remove.")


def driver_providers():
    return folder("05 — Provider Discovery", [
        item("Driver - Find Nearby Providers", "GET",
             "/api/v1/driver/providers/nearby",
             headers=[AUTH_HEADER],
             query_params={"lat": "9.0192", "lng": "38.7525", "radius_km": "10", "is_online": "true"},
             description="Search for nearby service providers with filters. Requires lat/lng. Optional: radius_km, is_online, service_type_id, min_rating, is_verified, search, sort_by, limit."),

        item("Driver - Find Providers (All Filters)", "GET",
             "/api/v1/driver/providers/nearby",
             headers=[AUTH_HEADER],
             query_params={
                 "lat": "9.0192", "lng": "38.7525", "radius_km": "25",
                 "is_online": "true", "service_type_id": "1",
                 "min_rating": "4.0", "is_verified": "true",
                 "sort_by": "rating", "limit": "20",
             },
             description="Advanced search with all available filters applied."),

        item("Driver - Get Provider Detail", "GET",
             "/api/v1/driver/providers/{{provider_id}}",
             headers=[AUTH_HEADER],
             description="View full provider profile, services, ratings, and availability."),

        item("Driver - View Provider Spare Parts", "GET",
             "/api/v1/driver/providers/{{provider_id}}/spare-parts",
             headers=[AUTH_HEADER],
             description="Browse spare parts available from a specific provider.",
             query_params={"search": "brake"}),
    ], "Discover and browse service providers near the driver's location.")


def driver_requests():
    return folder("06 — Service Requests & Appointments", [
        item("Driver - Create Emergency Request", "POST",
             "/api/v1/driver/requests/",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "service_type_id": 1,
                 "vehicle_id": "{{vehicle_id}}",
                 "provider_id": "{{provider_id}}",
                 "description": "Car engine overheating on Bole Road near Edna Mall",
                 "location": {"lat": 9.0054, "lng": 38.7636, "address": "Bole Road, Addis Ababa"},
                 "is_scheduled": False,
             },
             description="Create an emergency roadside assistance request.",
             post_script=SAVE_ID("request_id", "request_id")),

        item("Driver - Create Scheduled Appointment", "POST",
             "/api/v1/driver/requests/",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "service_type_id": 2,
                 "vehicle_id": "{{vehicle_id}}",
                 "provider_id": "{{provider_id}}",
                 "description": "Regular maintenance and oil change",
                 "location": {"lat": 9.0054, "lng": 38.7636, "address": "Bole Road, Addis Ababa"},
                 "is_scheduled": True,
                 "scheduled_time": "2026-06-01T10:00:00+03:00",
             },
             description="Book a scheduled appointment. Validates provider availability, daily capacity, and 2-hour-ahead minimum.",
             post_script=SAVE_ID("request_id", "request_id")),

        item("Driver - List Active Requests", "GET",
             "/api/v1/driver/requests/",
             headers=[AUTH_HEADER],
             query_params={"status_group": "active"},
             description="List all active (in-progress) service requests."),

        item("Driver - List Scheduled Appointments", "GET",
             "/api/v1/driver/requests/",
             headers=[AUTH_HEADER],
             query_params={"status_group": "scheduled"},
             description="List upcoming scheduled appointments, sorted by time."),

        item("Driver - List Request History", "GET",
             "/api/v1/driver/requests/",
             headers=[AUTH_HEADER],
             query_params={"status_group": "history"},
             description="List completed, cancelled, and rejected requests."),

        item("Driver - Get Request Detail", "GET",
             "/api/v1/driver/requests/{{request_id}}",
             headers=[AUTH_HEADER],
             description="View full request details including provider, quote, and status."),

        item("Driver - Track Request (Live)", "GET",
             "/api/v1/driver/requests/{{request_id}}/tracking",
             headers=[AUTH_HEADER],
             description="Get provider's live location and ETA for accepted/en-route requests."),

        item("Driver - Reschedule Appointment", "PATCH",
             "/api/v1/driver/requests/{{request_id}}/reschedule",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"scheduled_time": "2026-06-05T14:00:00+03:00"},
             description="Reschedule a pending/accepted appointment. Re-validates provider availability."),

        item("Driver - Cancel Request", "PATCH",
             "/api/v1/driver/requests/{{request_id}}/cancel",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"reason": "Found another provider closer"},
             description="Cancel a pending or accepted request."),

        item("Driver - Rebook Request", "POST",
             "/api/v1/driver/requests/{{request_id}}/rebook",
             headers=[AUTH_HEADER],
             description="Rebook a cancelled/rejected request as a new request to the dispatch pool."),

        item("Driver - Submit Review", "POST",
             "/api/v1/driver/requests/{{request_id}}/reviews",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "rating": 5,
                 "comment": "Excellent service, arrived quickly and fixed the issue professionally.",
             },
             description="Rate and review the provider after job completion.",
             post_script=SAVE_ID("review_id")),
    ], "Full service request lifecycle: create → track → reschedule → cancel → rebook → review.")


def driver_payments():
    return folder("07 — Payments", [
        item("Driver - Initiate Chapa Payment", "POST",
             "/api/v1/driver/requests/{{request_id}}/pay/chapa",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={},
             description="Initialize a Chapa checkout for the approved quote. Returns checkout_url."),

        item("Driver - Confirm Manual/Cash Payment", "POST",
             "/api/v1/driver/requests/{{request_id}}/pay/manual",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"amount": 1500.00, "method": "CASH"},
             description="Confirm a manual cash payment for the service."),
    ], "Payment flows: Chapa digital payment or cash confirmation.")


def driver_favorites():
    return folder("08 — Favorites", [
        item("Driver - List Favorite Providers", "GET",
             "/api/v1/driver/favorites/",
             headers=[AUTH_HEADER],
             description="List all providers saved as favorites."),

        item("Driver - Add Favorite Provider", "POST",
             "/api/v1/driver/favorites/",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"provider_id": "{{provider_id}}"},
             description="Save a provider to favorites."),

        item("Driver - Remove Favorite Provider", "DELETE",
             "/api/v1/driver/favorites/{{provider_id}}",
             headers=[AUTH_HEADER],
             description="Remove a provider from favorites."),
    ], "Manage favorite/saved providers.")


def driver_notifications():
    return folder("09 — Notifications", [
        item("Driver - List Notifications", "GET",
             "/api/v1/driver/notifications/",
             headers=[AUTH_HEADER],
             description="List all notifications for the driver."),

        item("Driver - Mark Notification Read", "PATCH",
             "/api/v1/driver/notifications/{{notification_id}}/read",
             headers=[AUTH_HEADER],
             description="Mark a single notification as read."),

        item("Driver - Mark All Read", "PATCH",
             "/api/v1/driver/notifications/read-all",
             headers=[AUTH_HEADER],
             description="Mark all notifications as read."),
    ], "Notification management.")


def driver_utils():
    return folder("10 — Utilities", [
        item("Driver - Get Presigned Upload URL", "POST",
             "/api/v1/driver/utils/upload-url",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"file_name": "damage_photo.jpg", "content_type": "image/jpeg"},
             description="Get a presigned S3 URL for client-side upload."),

        item("Driver - Upload File Directly", "POST",
             "/api/v1/driver/utils/upload",
             headers=[AUTH_HEADER],
             description="Upload a file directly (multipart/form-data). Attach file as 'file' form field."),
    ], "File upload utilities for photos and documents.")


def driver_support():
    return folder("11 — Support & Disputes", [
        item("Driver - List Support Threads", "GET",
             "/api/v1/driver/support/threads",
             headers=[AUTH_HEADER],
             description="List all support/dispute threads."),

        item("Driver - Create Support Thread", "POST",
             "/api/v1/driver/support/threads",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "subject": "Provider did not show up",
                 "thread_type": "DISPUTE",
                 "related_request_id": "{{request_id}}",
                 "initial_message": "I booked an appointment but the provider never arrived.",
             },
             description="Open a new support or dispute thread.",
             post_script=SAVE_ID("thread_id")),

        item("Driver - Get Thread Messages", "GET",
             "/api/v1/driver/support/threads/{{thread_id}}/messages",
             headers=[AUTH_HEADER],
             description="List messages in a support thread."),

        item("Driver - Send Thread Message", "POST",
             "/api/v1/driver/support/threads/{{thread_id}}/messages",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"content": "Can you please look into this urgently?"},
             description="Send a message in a support thread."),
    ], "Support tickets and dispute resolution.")


# ═══════════════════════════════════════════════════════════════════
# PROVIDER WEB APP
# ═══════════════════════════════════════════════════════════════════

def provider_auth():
    return folder("01 — Authentication", [
        item("Provider - Register Account", "POST",
             "/api/v1/provider/auth/register",
             headers=[JSON_HEADER],
             body={
                 "full_name": "Kassa Auto Garage",
                 "phone_number": "+251911234567",
                 "email": "kassa@autogarage.et",
                 "password": "GarageSecure2024!",
                 "service_category_ids": [1, 2],
             },
             description="Register a new service provider account. Returns JWT and starts onboarding.",
             post_script=SAVE_PROVIDER_TOKENS),

        item("Provider - Login", "POST",
             "/api/v1/provider/auth/login",
             headers=[JSON_HEADER],
             body={
                 "phone_number": "+251911234567",
                 "password": "GarageSecure2024!",
                 "device_token": "fcm_provider_token",
             },
             description="Provider login. Returns tokens, account_status, and onboarding_step.",
             post_script=SAVE_PROVIDER_TOKENS),

        item("Technician - Login with PIN", "POST",
             "/api/v1/provider/auth/tech/login",
             headers=[JSON_HEADER],
             body={
                 "phone_number": "+251922334455",
                 "pin": "123456",
                 "device_token": "fcm_tech_token",
             },
             description="Technician login using phone + 6-digit PIN.",
             post_script=SAVE_TECH_TOKENS),
    ], "Provider and technician authentication flows.")


def provider_onboarding():
    return folder("02 — Onboarding", [
        item("Provider - Get Business Details", "GET",
             "/api/v1/provider/onboarding/business",
             headers=[PROVIDER_AUTH],
             description="Get current business details (Step 2)."),

        item("Provider - Set Business Details", "PUT",
             "/api/v1/provider/onboarding/business",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "business_name": "Kassa Auto Garage & Towing",
                 "business_type": "GARAGE",
                 "phone_number": "+251911234567",
                 "email": "kassa@autogarage.et",
                 "description": "Full-service auto garage specializing in engine repair, towing, and roadside assistance in Addis Ababa.",
             },
             description="Step 2: Fill in business identity."),

        item("Provider - Get Location Details", "GET",
             "/api/v1/provider/onboarding/location",
             headers=[PROVIDER_AUTH],
             description="Get current location setup (Step 3)."),

        item("Provider - Set Location", "PUT",
             "/api/v1/provider/onboarding/location",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "latitude": 9.0192,
                 "longitude": 38.7525,
                 "address": "Bole Sub City, Woreda 03, Addis Ababa",
                 "operating_hours": "Mon-Sat 7:00-19:00",
             },
             description="Step 3: Set garage location and operating hours."),

        item("Provider - Submit Verification Docs", "POST",
             "/api/v1/provider/onboarding/submit-verification",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "business_license_url": "https://roadhero-bucket.s3.amazonaws.com/docs/license.pdf",
                 "id_document_url": "https://roadhero-bucket.s3.amazonaws.com/docs/id.jpg",
             },
             description="Step 4: Submit verification documents for admin review."),
    ], "Provider onboarding wizard: Business → Location → Verification.")


def provider_dashboard():
    return folder("03 — Dashboard", [
        item("Provider - Get Dashboard Metrics", "GET",
             "/api/v1/provider/dashboard/metrics",
             headers=[PROVIDER_AUTH],
             description="Dashboard summary: today's jobs, revenue, pending actions, rating."),
    ], "Provider dashboard overview.")


def provider_profile():
    return folder("04 — Profile & Settings", [
        item("Provider - Get Profile Settings", "GET",
             "/api/v1/provider/profile/settings",
             headers=[PROVIDER_AUTH],
             description="Get full provider profile and business settings."),

        item("Provider - Update Profile Settings", "PATCH",
             "/api/v1/provider/profile/settings",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "business_name": "Kassa Premium Auto Garage",
                 "description": "Updated: Full-service repair and premium towing services.",
                 "email": "info@kassagarage.et",
             },
             description="Update provider profile/business information."),

        item("Provider - Get Availability Status", "GET",
             "/api/v1/provider/profile/availability",
             headers=[PROVIDER_AUTH],
             description="Check current online/offline status."),

        item("Provider - Go Online", "PATCH",
             "/api/v1/provider/profile/availability",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"is_online": True},
             description="Set provider status to online (accepting requests)."),

        item("Provider - Go Offline", "PATCH",
             "/api/v1/provider/profile/availability",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"is_online": False},
             description="Set provider status to offline."),

        item("Provider - Get Notification Preferences", "GET",
             "/api/v1/provider/profile/notification-preferences",
             headers=[PROVIDER_AUTH],
             description="Get push notification preferences."),

        item("Provider - Update Notification Preferences", "PATCH",
             "/api/v1/provider/profile/notification-preferences",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"new_jobs": True, "quotes": True, "reviews": True, "system": False},
             description="Update notification preferences."),

        item("Provider - Change Password", "POST",
             "/api/v1/provider/profile/change-password",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"current_password": "GarageSecure2024!", "new_password": "NewGaragePass2025!"},
             description="Change the provider account password."),
    ], "Provider profile management, availability toggle, and notification preferences.")


def provider_services():
    return folder("05 — Service Catalog", [
        item("Provider - List Service Categories", "GET",
             "/api/v1/provider/services/categories",
             headers=[PROVIDER_AUTH],
             description="List all platform service categories for setup."),

        item("Provider - List My Services", "GET",
             "/api/v1/provider/services/",
             headers=[PROVIDER_AUTH],
             description="List all services offered by this provider."),

        item("Provider - Add Custom Service", "POST",
             "/api/v1/provider/services/",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "name": "Engine Diagnostic Scan",
                 "description": "Full OBD-II diagnostic scan with detailed report",
                 "category_id": 1,
                 "price": 800.00,
                 "duration_minutes": 45,
                 "is_active": True,
             },
             description="Add a new service to the provider's catalog.",
             post_script=SAVE_ID("service_id")),

        item("Provider - Update Service", "PATCH",
             "/api/v1/provider/services/{{service_id}}",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"price": 950.00, "is_active": True},
             description="Update service pricing or visibility."),

        item("Provider - Delete Service", "DELETE",
             "/api/v1/provider/services/{{service_id}}",
             headers=[PROVIDER_AUTH],
             description="Remove a service from the catalog."),
    ], "Manage the provider's service catalog and pricing.")


def provider_technicians():
    return folder("06 — Technician Management", [
        item("Provider - List Technicians", "GET",
             "/api/v1/provider/technicians/",
             headers=[PROVIDER_AUTH],
             description="List all technicians employed by this provider."),

        item("Provider - Add Technician", "POST",
             "/api/v1/provider/technicians/",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "full_name": "Dawit Haile",
                 "phone_number": "+251922334455",
                 "pin": "123456",
                 "specialties": ["Engine Repair", "Electrical"],
             },
             description="Register a new technician. Creates a User account with TECHNICIAN role.",
             post_script=SAVE_ID("technician_id")),

        item("Provider - Get Technician Detail", "GET",
             "/api/v1/provider/technicians/{{technician_id}}",
             headers=[PROVIDER_AUTH],
             description="View technician profile and assignment details."),

        item("Provider - Update Technician", "PUT",
             "/api/v1/provider/technicians/{{technician_id}}",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "full_name": "Dawit Haile",
                 "specialties": ["Engine Repair", "Electrical", "Towing"],
                 "is_active": True,
             },
             description="Update technician info or deactivate."),

        item("Provider - Delete Technician", "DELETE",
             "/api/v1/provider/technicians/{{technician_id}}",
             headers=[PROVIDER_AUTH],
             description="Soft-delete a technician (deactivate account)."),
    ], "Manage garage technicians: add, edit, deactivate.")


def provider_inventory():
    return folder("07 — Inventory", [
        item("Provider - List Inventory", "GET",
             "/api/v1/provider/inventory/",
             headers=[PROVIDER_AUTH],
             description="List all spare parts in stock."),

        item("Provider - Search Inventory", "GET",
             "/api/v1/provider/inventory/",
             headers=[PROVIDER_AUTH],
             query_params={"search": "brake pad"},
             description="Search inventory by name or SKU."),

        item("Provider - Add Spare Part", "POST",
             "/api/v1/provider/inventory/",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "name": "Brake Pad Set (Front)",
                 "sku": "BP-FRONT-001",
                 "category_id": 1,
                 "quantity": 25,
                 "unit_price": 1200.00,
                 "min_stock_level": 5,
                 "compatible_makes": [1, 2],
             },
             description="Add a new spare part to inventory.",
             post_script=SAVE_ID("part_id")),

        item("Provider - Get Spare Part Detail", "GET",
             "/api/v1/provider/inventory/{{part_id}}",
             headers=[PROVIDER_AUTH],
             description="View part details and stock level."),

        item("Provider - Update Spare Part", "PUT",
             "/api/v1/provider/inventory/{{part_id}}",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"name": "Brake Pad Set (Front) - Premium", "unit_price": 1400.00, "quantity": 30},
             description="Update spare part information."),

        item("Provider - Deduct Stock", "PATCH",
             "/api/v1/provider/inventory/{{part_id}}/deduct",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"quantity": 2, "reason": "Used in Job #{{job_id}}"},
             description="Deduct inventory quantity after use."),

        item("Provider - Delete Spare Part", "DELETE",
             "/api/v1/provider/inventory/{{part_id}}",
             headers=[PROVIDER_AUTH],
             description="Remove a spare part from inventory."),
    ], "Spare parts inventory management.")


def provider_jobs():
    return folder("08 — Job Queue", [
        item("Provider - List All Jobs", "GET",
             "/api/v1/provider/jobs/",
             headers=[PROVIDER_AUTH],
             description="List all jobs assigned to this provider."),

        item("Provider - List Pending Jobs", "GET",
             "/api/v1/provider/jobs/",
             headers=[PROVIDER_AUTH],
             query_params={"status": "PENDING"},
             description="Filter jobs by PENDING status."),

        item("Provider - List Scheduled Appointments", "GET",
             "/api/v1/provider/jobs/",
             headers=[PROVIDER_AUTH],
             query_params={"status": "scheduled"},
             description="List upcoming scheduled appointments sorted by time."),

        item("Provider - Accept Job", "POST",
             "/api/v1/provider/jobs/{{job_id}}/accept",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"technician_id": "{{technician_id}}", "eta_minutes": 25},
             description="Accept an incoming job request and optionally assign a technician."),

        item("Provider - Reject Job", "POST",
             "/api/v1/provider/jobs/{{job_id}}/reject",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"reason": "No available technicians at this time"},
             description="Reject an incoming job request with a reason."),

        item("Provider - Update Job Status → EN_ROUTE", "PATCH",
             "/api/v1/provider/jobs/{{job_id}}/status",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"status": "EN_ROUTE"},
             description="Transition job to EN_ROUTE (technician dispatched)."),

        item("Provider - Update Job Status → ARRIVED", "PATCH",
             "/api/v1/provider/jobs/{{job_id}}/status",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"status": "ARRIVED"},
             description="Transition job to ARRIVED (technician on site)."),

        item("Provider - Update Job Status → IN_PROGRESS", "PATCH",
             "/api/v1/provider/jobs/{{job_id}}/status",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"status": "IN_PROGRESS"},
             description="Transition job to IN_PROGRESS (work started)."),

        item("Provider - Finalize Job", "POST",
             "/api/v1/provider/jobs/{{job_id}}/finalize",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "total_amount": 2500.00,
                 "payment_method": "CASH",
                 "notes": "Replaced brake pads and performed alignment check.",
             },
             description="Finalize a completed job with amount and payment method."),

        item("Provider - Create Quote for Job", "POST",
             "/api/v1/provider/jobs/{{job_id}}/quotes",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "notes": "Engine diagnostic shows alternator issue. Quote includes parts and labor.",
                 "valid_until": "2026-06-10T18:00:00+03:00",
             },
             description="Create a new service quote on a job. Add line items separately.",
             post_script=SAVE_ID("quote_id")),

        item("Provider - Send Job Message", "POST",
             "/api/v1/provider/jobs/{{job_id}}/messages",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"content": "We have started working on your vehicle. Estimated 2 hours."},
             description="Send an in-job chat message to the driver."),

        item("Provider - Get Job Messages", "GET",
             "/api/v1/provider/jobs/{{job_id}}/messages",
             headers=[PROVIDER_AUTH],
             description="List all messages in a job thread."),
    ], "Job lifecycle: list → accept/reject → status updates → finalize → quote → messaging.")


def provider_quotes():
    return folder("09 — Quote Engine", [
        item("Provider - Get Quote Detail", "GET",
             "/api/v1/provider/quotes/{{quote_id}}",
             headers=[PROVIDER_AUTH],
             description="View quote with all line items and totals."),

        item("Provider - Add Line Item (Part)", "POST",
             "/api/v1/provider/quotes/{{quote_id}}/items",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "item_type": "PART",
                 "description": "Alternator Belt",
                 "quantity": 1,
                 "unit_price": 850.00,
                 "spare_part_id": "{{part_id}}",
             },
             description="Add a spare part line item to the quote."),

        item("Provider - Add Line Item (Labor)", "POST",
             "/api/v1/provider/quotes/{{quote_id}}/items",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "item_type": "LABOR",
                 "description": "Alternator replacement labor",
                 "quantity": 2,
                 "unit_price": 500.00,
             },
             description="Add a labor charge line item to the quote."),

        item("Provider - Remove Line Item", "DELETE",
             "/api/v1/provider/quotes/{{quote_id}}/items/1",
             headers=[PROVIDER_AUTH],
             description="Remove a line item from the quote."),

        item("Provider - Submit Quote to Driver", "POST",
             "/api/v1/provider/quotes/{{quote_id}}/submit",
             headers=[PROVIDER_AUTH],
             description="Submit the finalized quote to the driver for approval."),

        item("Driver - Approve Quote", "POST",
             "/api/v1/provider/quotes/{{quote_id}}/approve",
             headers=[AUTH_HEADER],
             description="Driver approves the service quote. Creates payment hold."),

        item("Driver - Reject Quote", "POST",
             "/api/v1/provider/quotes/{{quote_id}}/reject",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"reason": "Price too high for the work described", "counter_offer": 1800.00},
             description="Driver rejects the quote with optional counter-offer."),
    ], "Quote creation, line items, submission, and driver approval/rejection workflow.")


def provider_revenue():
    return folder("10 — Revenue Journal", [
        item("Provider - List Transactions", "GET",
             "/api/v1/provider/revenue/transactions",
             headers=[PROVIDER_AUTH],
             description="List all revenue transactions."),

        item("Provider - List Transactions (Date Filter)", "GET",
             "/api/v1/provider/revenue/transactions",
             headers=[PROVIDER_AUTH],
             query_params={"date_from": "2026-05-01", "date_to": "2026-05-31"},
             description="Filter transactions by date range."),

        item("Provider - Log Walk-in Revenue", "POST",
             "/api/v1/provider/revenue/walk-in",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "amount": 3500.00,
                 "description": "Walk-in customer oil change and filter replacement",
                 "customer_name": "Yohannes Tekle",
                 "payment_method": "CASH",
             },
             description="Log revenue from a walk-in customer (not through the platform)."),

        item("Provider - Export Revenue CSV", "GET",
             "/api/v1/provider/revenue/export",
             headers=[PROVIDER_AUTH],
             query_params={"date_from": "2026-05-01", "date_to": "2026-05-31"},
             description="Export revenue transactions as CSV for accounting."),
    ], "Revenue tracking, walk-in logging, and CSV export.")


def provider_subscriptions():
    return folder("11 — Subscriptions", [
        item("Provider - Get Subscription Status", "GET",
             "/api/v1/provider/subscriptions/status",
             headers=[PROVIDER_AUTH],
             description="Check current subscription status, plan, and expiry date."),

        item("Provider - Submit Payment Proof", "POST",
             "/api/v1/provider/subscriptions/submit-proof",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "reference_number": "TXN-2026-05-15-001",
                 "proof_url": "https://roadhero-bucket.s3.amazonaws.com/proofs/payment_screenshot.jpg",
             },
             description="Submit manual payment proof for admin verification."),

        item("Provider - Initiate Gateway Payment", "POST",
             "/api/v1/provider/subscriptions/pay",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"plan_id": 1},
             description="Initiate Chapa checkout for subscription payment."),
    ], "Subscription management and payment.")


def provider_availability():
    return folder("12 — Availability & Scheduling", [
        item("Provider - List Weekly Availability", "GET",
             "/api/v1/provider/availability/",
             headers=[PROVIDER_AUTH],
             description="List all weekly availability slots (day + time ranges)."),

        item("Provider - Add Availability Slot", "POST",
             "/api/v1/provider/availability/",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "day_of_week": 0,
                 "open_time": "08:00",
                 "close_time": "18:00",
                 "is_available": True,
                 "max_concurrent_jobs": 5,
             },
             description="Add a weekly availability slot (0=Monday, 6=Sunday)."),

        item("Provider - Delete Availability Slot", "DELETE",
             "/api/v1/provider/availability/1/",
             headers=[PROVIDER_AUTH],
             description="Remove a weekly availability slot."),

        item("Provider - List Unavailable Dates", "GET",
             "/api/v1/provider/availability/unavailable/",
             headers=[PROVIDER_AUTH],
             description="List one-off closure/unavailable dates."),

        item("Provider - Add Unavailable Date", "POST",
             "/api/v1/provider/availability/unavailable/",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "date": "2026-06-15",
                 "reason": "Public holiday — Downfall of the Derg",
             },
             description="Mark a specific date as unavailable."),

        item("Provider - Remove Unavailable Date", "DELETE",
             "/api/v1/provider/availability/unavailable/1/",
             headers=[PROVIDER_AUTH],
             description="Remove an unavailable date."),
    ], "Weekly schedule slots and one-off closure dates for appointment booking.")


def provider_reviews():
    return folder("13 — Reviews", [
        item("Provider - List Reviews", "GET",
             "/api/v1/provider/reviews/",
             headers=[PROVIDER_AUTH],
             description="List all reviews received from drivers."),

        item("Provider - Reply to Review", "POST",
             "/api/v1/provider/reviews/{{review_id}}/reply",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"reply": "Thank you for your feedback! We always strive to provide the best service."},
             description="Post a public reply to a driver review."),

        item("Provider - Resolve Review", "POST",
             "/api/v1/provider/reviews/{{review_id}}/resolve",
             headers=[PROVIDER_AUTH],
             description="Mark a negative review as resolved/addressed."),
    ], "Review management and public responses.")


def provider_notifications():
    return folder("14 — Notifications", [
        item("Provider - List Notifications", "GET",
             "/api/v1/provider/notifications/",
             headers=[PROVIDER_AUTH],
             description="List all provider notifications."),

        item("Provider - Mark Notification Read", "PATCH",
             "/api/v1/provider/notifications/{{notification_id}}/read",
             headers=[PROVIDER_AUTH],
             description="Mark a single notification as read."),

        item("Provider - Mark All Read", "PATCH",
             "/api/v1/provider/notifications/read-all",
             headers=[PROVIDER_AUTH],
             description="Mark all notifications as read."),
    ], "Provider notification management.")


def provider_analytics():
    return folder("15 — Analytics", [
        item("Provider - Revenue Breakdown", "GET",
             "/api/v1/provider/analytics/revenue",
             headers=[PROVIDER_AUTH],
             query_params={"days": "30"},
             description="Revenue analytics breakdown for the last N days."),

        item("Provider - Top Selling Parts", "GET",
             "/api/v1/provider/analytics/top-parts",
             headers=[PROVIDER_AUTH],
             query_params={"limit": "10"},
             description="Top selling spare parts by quantity."),

        item("Provider - Technician Performance", "GET",
             "/api/v1/provider/analytics/technicians",
             headers=[PROVIDER_AUTH],
             description="Performance metrics per technician: jobs, rating, completion time."),
    ], "Business intelligence and performance analytics.")


def provider_utils():
    return folder("16 — Utilities", [
        item("Provider - Get Upload URL", "POST",
             "/api/v1/provider/utils/upload-url",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"file_name": "license.pdf", "content_type": "application/pdf"},
             description="Get a presigned S3 URL for file upload."),

        item("Provider - Upload File Directly", "POST",
             "/api/v1/provider/utils/upload",
             headers=[PROVIDER_AUTH],
             description="Upload a file directly (multipart/form-data)."),
    ], "File upload utilities.")


def provider_support():
    return folder("17 — Support & Disputes", [
        item("Provider - List Support Threads", "GET",
             "/api/v1/provider/support/threads",
             headers=[PROVIDER_AUTH],
             description="List all support/dispute threads."),

        item("Provider - Create Support Thread", "POST",
             "/api/v1/provider/support/threads",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={
                 "subject": "Subscription payment not reflecting",
                 "thread_type": "SUPPORT",
                 "initial_message": "I made a payment yesterday but my subscription still shows EXPIRED.",
             },
             description="Open a new support thread.",
             post_script=SAVE_ID("thread_id")),

        item("Provider - Get Thread Messages", "GET",
             "/api/v1/provider/support/threads/{{thread_id}}/messages",
             headers=[PROVIDER_AUTH],
             description="List messages in a support thread."),

        item("Provider - Send Thread Message", "POST",
             "/api/v1/provider/support/threads/{{thread_id}}/messages",
             headers=[PROVIDER_AUTH, JSON_HEADER],
             body={"content": "Here is the payment receipt screenshot."},
             description="Send a message in the thread."),

        item("Provider - Resolve Thread", "POST",
             "/api/v1/provider/support/threads/{{thread_id}}/resolve",
             headers=[PROVIDER_AUTH],
             description="Mark a support thread as resolved."),
    ], "Support and dispute management.")


# ═══════════════════════════════════════════════════════════════════
# TECHNICIAN APP
# ═══════════════════════════════════════════════════════════════════

def technician_app():
    return folder("Technician App", [
        item("Technician - Get Profile", "GET",
             "/api/v1/provider/tech/profile",
             headers=[TECH_AUTH],
             description="View technician profile and assigned garage."),

        item("Technician - Active Job Queue", "GET",
             "/api/v1/provider/tech/jobs",
             headers=[TECH_AUTH],
             description="List currently assigned active jobs."),

        item("Technician - Job History", "GET",
             "/api/v1/provider/tech/jobs/history",
             headers=[TECH_AUTH],
             description="View completed job history."),

        item("Technician - Update Status → EN_ROUTE", "PATCH",
             "/api/v1/provider/tech/jobs/{{job_id}}/status",
             headers=[TECH_AUTH, JSON_HEADER],
             body={"status": "EN_ROUTE"},
             description="Technician marks themselves as en route to the job location."),

        item("Technician - Update Status → ARRIVED", "PATCH",
             "/api/v1/provider/tech/jobs/{{job_id}}/status",
             headers=[TECH_AUTH, JSON_HEADER],
             body={"status": "ARRIVED"},
             description="Technician has arrived at the job site."),

        item("Technician - Update Status → IN_PROGRESS", "PATCH",
             "/api/v1/provider/tech/jobs/{{job_id}}/status",
             headers=[TECH_AUTH, JSON_HEADER],
             body={"status": "IN_PROGRESS"},
             description="Work has started."),

        item("Technician - Update Status → COMPLETED", "PATCH",
             "/api/v1/provider/tech/jobs/{{job_id}}/status",
             headers=[TECH_AUTH, JSON_HEADER],
             body={"status": "COMPLETED"},
             description="Job completed by technician."),
    ], "Technician mobile app: login, view assigned jobs, update job status in the field.")


# ═══════════════════════════════════════════════════════════════════
# ADMIN
# ═══════════════════════════════════════════════════════════════════

def admin_flow():
    return folder("Admin Panel", [
        item("Admin - List Pending Provider Approvals", "GET",
             "/api/v1/analytics/admin/providers/pending/",
             headers=[AUTH_HEADER],
             description="List all providers awaiting verification approval."),

        item("Admin - Verify/Approve Provider", "POST",
             "/api/v1/analytics/admin/providers/{{provider_id}}/verify/",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={"action": "approve"},
             description="Approve or reject a provider's verification. Actions: approve, reject."),

        item("Admin - Monitor All Requests", "GET",
             "/api/v1/analytics/admin/requests/",
             headers=[AUTH_HEADER],
             description="Monitor all service requests platform-wide."),

        item("Admin - Generate Report", "GET",
             "/api/v1/analytics/admin/reports/",
             headers=[AUTH_HEADER],
             query_params={"report_type": "monthly", "date_from": "2026-05-01", "date_to": "2026-05-31"},
             description="Generate platform analytics reports."),

        item("Admin - Broadcast Announcement", "POST",
             "/api/v1/analytics/admin/announcements/",
             headers=[AUTH_HEADER, JSON_HEADER],
             body={
                 "title": "Scheduled Maintenance",
                 "message": "The platform will undergo maintenance on June 1st from 2:00-4:00 AM EAT.",
                 "target_role": "ALL",
             },
             description="Send broadcast announcements to all users or specific roles."),

        item("Admin - Dashboard Overview", "GET",
             "/api/v1/analytics/admin/dashboard/",
             headers=[AUTH_HEADER],
             description="Admin dashboard with platform-wide KPIs."),
    ], "Admin endpoints: provider approvals, monitoring, reports, announcements.")


# ═══════════════════════════════════════════════════════════════════
# LEGACY / SHARED
# ═══════════════════════════════════════════════════════════════════

def legacy_shared():
    return folder("Legacy & Shared APIs", [
        folder("Authentication (Legacy)", [
            item("Legacy - Register", "POST", "/api/v1/auth/register/",
                 headers=[JSON_HEADER],
                 body={"phone_number": "+251912345678", "full_name": "Test User", "password": "TestPass123!", "role": "DRIVER"},
                 description="Legacy registration endpoint (apps.users)."),
            item("Legacy - Login", "POST", "/api/v1/auth/login/",
                 headers=[JSON_HEADER],
                 body={"phone_number": "+251912345678", "password": "TestPass123!"},
                 description="Legacy login endpoint."),
            item("Legacy - Request OTP", "POST", "/api/v1/auth/otp/request/",
                 headers=[JSON_HEADER],
                 body={"phone_number": "+251912345678", "purpose": "REGISTRATION"},
                 description="Request OTP for verification."),
            item("Legacy - Verify OTP", "POST", "/api/v1/auth/otp/verify/",
                 headers=[JSON_HEADER],
                 body={"phone_number": "+251912345678", "code": "123456"},
                 description="Verify OTP code."),
            item("Legacy - Password Reset Request", "POST", "/api/v1/auth/password/reset/request/",
                 headers=[JSON_HEADER],
                 body={"phone_number": "+251912345678"},
                 description="Request password reset OTP."),
            item("Legacy - Password Reset Confirm", "POST", "/api/v1/auth/password/reset/confirm/",
                 headers=[JSON_HEADER],
                 body={"phone_number": "+251912345678", "code": "123456", "new_password": "NewPass123!"},
                 description="Confirm password reset with OTP."),
            item("Legacy - Token Refresh", "POST", "/api/v1/auth/token/refresh/",
                 headers=[JSON_HEADER],
                 body={"refresh": "{{refresh_token}}"},
                 description="Refresh access token."),
            item("Legacy - Logout", "POST", "/api/v1/auth/logout/",
                 headers=[AUTH_HEADER, JSON_HEADER],
                 body={"refresh": "{{refresh_token}}"},
                 description="Logout and blacklist token."),
        ], "Legacy authentication endpoints from apps.users. Use Driver/Provider-specific auth for new integrations."),

        folder("Services (Legacy)", [
            item("Legacy - List Service Categories", "GET", "/api/v1/services/categories/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Create Service Request", "POST", "/api/v1/services/requests/",
                 headers=[AUTH_HEADER, JSON_HEADER],
                 body={"category": 1, "description": "Flat tire", "latitude": 9.0054, "longitude": 38.7636}),
            item("Legacy - List Requests", "GET", "/api/v1/services/requests/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Get Request Detail", "GET", "/api/v1/services/requests/{{request_id}}/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Cancel Request", "POST", "/api/v1/services/requests/{{request_id}}/cancel/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Incoming Requests (Provider)", "GET", "/api/v1/services/incoming/",
                 headers=[PROVIDER_AUTH]),
            item("Legacy - Accept Request", "POST", "/api/v1/services/requests/{{request_id}}/accept/",
                 headers=[PROVIDER_AUTH]),
            item("Legacy - Reject Request", "POST", "/api/v1/services/requests/{{request_id}}/reject/",
                 headers=[PROVIDER_AUTH]),
            item("Legacy - Update Request Status", "PATCH", "/api/v1/services/requests/{{request_id}}/status/",
                 headers=[PROVIDER_AUTH, JSON_HEADER],
                 body={"status": "IN_PROGRESS"}),
            item("Legacy - Nearby Providers", "GET", "/api/v1/services/nearby-providers/",
                 headers=[AUTH_HEADER],
                 query_params={"lat": "9.0192", "lng": "38.7525"}),
            item("Legacy - List Appointments", "GET", "/api/v1/services/appointments/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Create Appointment", "POST", "/api/v1/services/appointments/",
                 headers=[AUTH_HEADER, JSON_HEADER],
                 body={"provider": "{{provider_id}}", "category": 1, "scheduled_time": "2026-06-01T10:00:00+03:00"}),
            item("Legacy - List Favorites", "GET", "/api/v1/services/favorites/",
                 headers=[AUTH_HEADER]),
        ], "Legacy service endpoints. Use /api/v1/driver/ and /api/v1/provider/ for new integrations."),

        folder("Notifications (Legacy)", [
            item("Legacy - List Notifications", "GET", "/api/v1/notifications/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Mark Read", "PATCH", "/api/v1/notifications/{{notification_id}}/read/",
                 headers=[AUTH_HEADER]),
            item("Legacy - Mark All Read", "PATCH", "/api/v1/notifications/read-all/",
                 headers=[AUTH_HEADER]),
        ]),

        folder("Subscriptions (Legacy)", [
            item("Legacy - Subscription Status", "GET", "/api/v1/subscriptions/status/",
                 headers=[PROVIDER_AUTH]),
            item("Legacy - Initiate Payment", "POST", "/api/v1/subscriptions/initiate/",
                 headers=[PROVIDER_AUTH, JSON_HEADER],
                 body={"plan_id": 1}),
            item("Legacy - Payment History", "GET", "/api/v1/subscriptions/history/",
                 headers=[PROVIDER_AUTH]),
        ]),

        folder("Inventory (Legacy)", [
            item("Legacy - Part Categories", "GET", "/api/v1/inventory/categories/",
                 headers=[PROVIDER_AUTH]),
            item("Legacy - List Parts", "GET", "/api/v1/inventory/parts/",
                 headers=[PROVIDER_AUTH]),
            item("Legacy - Part Detail", "GET", "/api/v1/inventory/parts/{{part_id}}/",
                 headers=[PROVIDER_AUTH]),
        ]),
    ], "Legacy endpoints preserved for backward compatibility. Prefer the new Driver/Provider APIs.")


# ═══════════════════════════════════════════════════════════════════
# WEBHOOKS
# ═══════════════════════════════════════════════════════════════════

def webhooks():
    return folder("Webhooks", [
        item("Chapa Payment Webhook", "POST",
             "/api/v1/webhooks/chapa",
             headers=[JSON_HEADER],
             body={
                 "event": "charge.success",
                 "tx_ref": "RH-JOB-xxxx",
                 "status": "success",
                 "amount": 2500.00,
                 "currency": "ETB",
             },
             description="Chapa payment callback webhook. Called by Chapa servers on payment completion."),
    ], "External webhook endpoints for payment providers.")


# ═══════════════════════════════════════════════════════════════════
# BUILD COLLECTION
# ═══════════════════════════════════════════════════════════════════

def build_collection():
    return {
        "info": {
            "_postman_id": COLLECTION_ID,
            "name": "RoadHero API — Complete Platform Suite v2.0",
            "description": (
                "# RoadHero API Collection v2.0\n\n"
                "Complete API integration suite for the RoadHero Ethiopian roadside assistance platform.\n\n"
                "## Structure\n"
                "- **Driver App** — Full driver workflow: auth → vehicles → find providers → request service → track → pay → review\n"
                "- **Provider Web App** — Full provider workflow: auth → onboarding → manage services → handle jobs → quotes → revenue\n"
                "- **Technician App** — Field technician: login → view jobs → update status\n"
                "- **Admin Panel** — Platform management: approvals, monitoring, reports\n"
                "- **Legacy APIs** — Backward-compatible endpoints (prefer new APIs)\n"
                "- **Webhooks** — External payment callbacks\n\n"
                "## Quick Start\n"
                "1. Import this collection and the matching environment\n"
                "2. Set `base_url` in your environment (default: https://roadhero.online)\n"
                "3. Run **Driver - Register** → **Verify OTP** → tokens auto-saved\n"
                "4. Run **Provider - Register** → **Login** → tokens auto-saved\n"
                "5. Execute requests sequentially within each folder\n\n"
                "## Auth\n"
                "All authenticated endpoints use `Bearer {{access_token}}` (driver) or `Bearer {{provider_access_token}}` (provider). "
                "Login/register requests auto-save tokens to environment variables.\n\n"
                "## Variables\n"
                "Dynamic IDs (vehicle_id, request_id, quote_id, etc.) are auto-captured from response bodies via post-response scripts."
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": [
            folder("Driver App", [
                driver_meta(),
                driver_auth(),
                driver_profile(),
                driver_vehicles(),
                driver_providers(),
                driver_requests(),
                driver_payments(),
                driver_favorites(),
                driver_notifications(),
                driver_utils(),
                driver_support(),
            ], "Complete driver-facing API. Execute folders sequentially for a full end-to-end workflow."),

            folder("Provider Web App", [
                provider_auth(),
                provider_onboarding(),
                provider_dashboard(),
                provider_profile(),
                provider_services(),
                provider_technicians(),
                provider_inventory(),
                provider_jobs(),
                provider_quotes(),
                provider_revenue(),
                provider_subscriptions(),
                provider_availability(),
                provider_reviews(),
                provider_notifications(),
                provider_analytics(),
                provider_utils(),
                provider_support(),
            ], "Complete provider-facing API. Covers onboarding through daily operations."),

            technician_app(),
            admin_flow(),
            legacy_shared(),
            webhooks(),
        ],
    }


def build_environments():
    base = {
        "base_url": "", "access_token": "", "refresh_token": "",
        "provider_access_token": "", "provider_refresh_token": "",
        "tech_access_token": "", "tech_refresh_token": "", "tech_pin": "",
        "otp_code": "", "driver_id": "", "provider_id": "1",
        "vehicle_id": "1", "make_id": "1", "request_id": "1",
        "notification_id": "1", "job_id": "1", "technician_id": "1",
        "service_id": "1", "part_id": "1", "review_id": "1",
        "quote_id": "1", "thread_id": "1",
    }

    def make_env(name, base_url, env_id=None):
        return {
            "id": env_id or str(uuid.uuid4()),
            "name": f"RoadHero — {name}",
            "values": [
                {"key": k, "value": base_url if k == "base_url" else v,
                 "enabled": True,
                 "type": "secret" if "token" in k else "default"}
                for k, v in base.items()
            ],
            "_postman_variable_scope": "environment",
            "_postman_exported_at": datetime.utcnow().isoformat() + "Z",
            "_postman_exported_using": "RoadHero Generator v2.0",
        }

    return {
        "local": make_env("Local", "http://localhost:8000"),
        "staging": make_env("Staging", "https://staging.roadhero.online"),
        "production": make_env("Production", "https://roadhero.online"),
    }


# ═══════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import os

    out_dir = os.path.dirname(os.path.abspath(__file__))

    # Collection
    collection = build_collection()
    col_path = os.path.join(out_dir, "RoadHero_API_v2.postman_collection.json")
    with open(col_path, "w") as f:
        json.dump(collection, f, indent=2)
    print(f"Collection written: {col_path}")

    # Count requests
    def count_requests(items):
        c = 0
        for i in items:
            if "item" in i:
                c += count_requests(i["item"])
            else:
                c += 1
        return c

    total = count_requests(collection["item"])
    print(f"Total requests: {total}")

    # Environments
    envs = build_environments()
    for key, env in envs.items():
        env_path = os.path.join(out_dir, f"RoadHero_{key}.postman_environment.json")
        with open(env_path, "w") as f:
            json.dump(env, f, indent=2)
        print(f"Environment written: {env_path}")

    print("\nDone! Import all files into Postman.")
