#!/usr/bin/env python3
"""
Generate exhaustive Postman Collection & Environment for RoadHero API.
Run: python postman/generate_collection.py
Outputs: postman/RoadHero_API.postman_collection.json
         postman/RoadHero_API.postman_environment.json
"""
import json, uuid, os

BASE = "{{base_url}}"
J = "application/json"

def _id(): return str(uuid.uuid4())

# ── Auto-save scripts for login/register responses ──

DRIVER_LOGIN_TEST_SCRIPT = [
    "if (pm.response.code === 200 || pm.response.code === 201) {",
    "    var json = pm.response.json();",
    "    var data = json.data || json;",
    "    if (data.access) {",
    "        pm.collectionVariables.set('access_token', data.access);",
    "        pm.collectionVariables.set('refresh_token', data.refresh);",
    "        console.log('✅ Driver tokens saved');",
    "    }",
    "    if (data.token) {",
    "        pm.collectionVariables.set('access_token', data.token);",
    "        pm.collectionVariables.set('refresh_token', data.refresh);",
    "        console.log('✅ Driver tokens saved');",
    "    }",
    "}",
]

PROVIDER_LOGIN_TEST_SCRIPT = [
    "if (pm.response.code === 200 || pm.response.code === 201) {",
    "    var json = pm.response.json();",
    "    var data = json.data || json;",
    "    if (data.token) {",
    "        pm.collectionVariables.set('provider_access_token', data.token);",
    "        pm.collectionVariables.set('provider_refresh_token', data.refresh);",
    "        console.log('✅ Provider tokens saved');",
    "    }",
    "}",
]

# ── Auth configs ──

DRIVER_BEARER_AUTH = {
    "type": "bearer",
    "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}],
}

PROVIDER_BEARER_AUTH = {
    "type": "bearer",
    "bearer": [{"key": "token", "value": "{{provider_access_token}}", "type": "string"}],
}

TECH_BEARER_AUTH = {
    "type": "bearer",
    "bearer": [{"key": "token", "value": "{{tech_access_token}}", "type": "string"}],
}

NO_AUTH = {"type": "noauth"}

INHERIT_AUTH = None  # Use parent folder's auth

TECH_LOGIN_TEST_SCRIPT = [
    "if (pm.response.code === 200 || pm.response.code === 201) {",
    "    var json = pm.response.json();",
    "    var data = json.data || json;",
    "    if (data.token) {",
    "        pm.collectionVariables.set('tech_access_token', data.token);",
    "        pm.collectionVariables.set('tech_refresh_token', data.refresh);",
    "        console.log('✅ Technician tokens saved (from token)');",
    "    } else if (data.access) {",
    "        pm.collectionVariables.set('tech_access_token', data.access);",
    "        pm.collectionVariables.set('tech_refresh_token', data.refresh);",
    "        console.log('✅ Technician tokens saved (from access)');",
    "    }",
    "    if (data.technician && data.technician.id) {",
    "        pm.collectionVariables.set('technician_id', data.technician.id);",
    "        console.log('✅ technician_id saved: ' + data.technician.id);",
    "    }",
    "}",
]


def req(name, method, url, body=None, qs=None, auth="inherit", desc="", test_script=None, is_formdata=False):
    """Build a single Postman request item."""
    h = []
    if not is_formdata:
        h.append({"key": "Content-Type", "value": J})

    item = {
        "name": name,
        "request": {
            "method": method,
            "header": h,
            "url": {"raw": url, "host": [BASE], "path": url.replace(BASE+"/","").split("/")},
            "description": desc,
        },
        "response": [],
    }

    # Auth: "inherit" = use parent, "none" = no auth, or a dict = custom auth
    if auth == "none":
        item["request"]["auth"] = NO_AUTH
    elif auth == "inherit":
        pass  # Inherits from parent folder
    elif isinstance(auth, dict):
        item["request"]["auth"] = auth

    if body is not None:
        if is_formdata:
            item["request"]["body"] = {
                "mode": "formdata",
                "formdata": [{"key": k, "value": v, "type": "text"} for k, v in body.items()],
            }
        else:
            item["request"]["body"] = {"mode":"raw","raw":json.dumps(body,indent=2),"options":{"raw":{"language":"json"}}}
    if qs:
        item["request"]["url"]["query"] = [{"key":k,"value":v} for k,v in qs.items()]

    # Add test scripts (for auto-saving tokens)
    if test_script:
        item["event"] = [{
            "listen": "test",
            "script": {"type": "text/javascript", "exec": test_script},
        }]

    return item

def folder(name, items, desc="", auth=None):
    f = {"name": name, "description": desc, "item": items}
    if auth is not None:
        f["auth"] = auth
    return f

# ══════════════════════════════════════════════════════════════════
# DRIVER APP ENDPOINTS
# ══════════════════════════════════════════════════════════════════

driver_meta = folder("Meta & Reference Data", [
    req("List Vehicle Makes", "GET", f"{BASE}/api/v1/driver/meta/vehicle-makes", auth="none"),
    req("List Models by Make", "GET", f"{BASE}/api/v1/driver/meta/vehicle-makes/1/models", auth="none"),
    req("List Service Types", "GET", f"{BASE}/api/v1/driver/meta/service-types", auth="none"),
])

driver_auth = folder("Authentication", [
    req("Register (Valid)", "POST", f"{BASE}/api/v1/driver/auth/register", auth="none", body={
        "phone_number": "+251911223344",
        "full_name": "Abebe Kebede",
        "password": "SecurePass123!",
        "vehicle": {"make_id": 1, "model_id": 1, "plate_number": "AA-12345"}
    }),
    req("Register (Missing Phone)", "POST", f"{BASE}/api/v1/driver/auth/register", auth="none", body={
        "full_name": "Abebe Kebede", "password": "SecurePass123!"
    }),
    req("Register (Duplicate Phone)", "POST", f"{BASE}/api/v1/driver/auth/register", auth="none", body={
        "phone_number": "+251911223344", "full_name": "Abebe Kebede", "password": "SecurePass123!"
    }),
    req("Register (Short Password)", "POST", f"{BASE}/api/v1/driver/auth/register", auth="none", body={
        "phone_number": "+251911999999", "full_name": "Test", "password": "short"
    }),
    req("Verify OTP (Valid)", "POST", f"{BASE}/api/v1/driver/auth/verify-otp", auth="none", body={
        "phone_number": "+251911223344", "otp": "{{otp_code}}"
    }, test_script=DRIVER_LOGIN_TEST_SCRIPT),
    req("Verify OTP (Invalid Code)", "POST", f"{BASE}/api/v1/driver/auth/verify-otp", auth="none", body={
        "phone_number": "+251911223344", "otp": "000000"
    }),
    req("Login (Valid)", "POST", f"{BASE}/api/v1/driver/auth/login", auth="none", body={
        "phone_number": "+251911223344", "password": "SecurePass123!"
    }, test_script=DRIVER_LOGIN_TEST_SCRIPT),
    req("Login (Invalid Credentials)", "POST", f"{BASE}/api/v1/driver/auth/login", auth="none", body={
        "phone_number": "+251911223344", "password": "WrongPassword"
    }),
    req("Login (Non-existent User)", "POST", f"{BASE}/api/v1/driver/auth/login", auth="none", body={
        "phone_number": "+251900000001", "password": "anything"
    }),
    req("Refresh Token", "POST", f"{BASE}/api/v1/driver/auth/token/refresh/", auth="none", body={
        "refresh": "{{refresh_token}}"
    }, test_script=DRIVER_LOGIN_TEST_SCRIPT),
    req("Logout", "POST", f"{BASE}/api/v1/driver/auth/logout", body={"refresh": "{{refresh_token}}"}),
    req("Logout (No Token)", "POST", f"{BASE}/api/v1/driver/auth/logout", auth="none", body={}),
    req("Forgot Password", "POST", f"{BASE}/api/v1/driver/auth/forgot-password", auth="none", body={
        "phone_number": "+251911223344"
    }),
    req("Reset Password (Valid)", "POST", f"{BASE}/api/v1/driver/auth/reset-password", auth="none", body={
        "phone_number": "+251911223344", "otp": "{{otp_code}}", "new_password": "NewSecure456!"
    }),
    req("Reset Password (Invalid OTP)", "POST", f"{BASE}/api/v1/driver/auth/reset-password", auth="none", body={
        "phone_number": "+251911223344", "otp": "000000", "new_password": "NewSecure456!"
    }),
])

driver_profile = folder("Profile & Settings", [
    req("Get Profile", "GET", f"{BASE}/api/v1/driver/users/me"),
    req("Get Profile (Unauthorized)", "GET", f"{BASE}/api/v1/driver/users/me", auth="none"),
    req("Update Profile", "PUT", f"{BASE}/api/v1/driver/users/me", body={
        "full_name": "Abebe K.", "email": "abebe@example.com", "language": "AM"
    }),
    req("Get Settings", "GET", f"{BASE}/api/v1/driver/users/me/settings"),
    req("Update Settings (Language)", "PATCH", f"{BASE}/api/v1/driver/users/me/settings", body={
        "language": "AM"
    }),
    req("Update Settings (Push Notifications)", "PATCH", f"{BASE}/api/v1/driver/users/me/settings", body={
        "push_notifications": False
    }),
    req("Update Settings (Invalid Language)", "PATCH", f"{BASE}/api/v1/driver/users/me/settings", body={
        "language": "XX"
    }),
    req("List Payment Methods", "GET", f"{BASE}/api/v1/driver/users/me/payment-methods"),
    req("Telebirr Initiate", "POST", f"{BASE}/api/v1/driver/users/me/payment-methods/telebirr/initiate", body={
        "phone_number": "+251911223344"
    }),
    req("Telebirr Verify", "POST", f"{BASE}/api/v1/driver/users/me/payment-methods/telebirr/verify", body={
        "otp": "123456"
    }),
])

driver_vehicles = folder("Vehicles", [
    req("List Vehicles", "GET", f"{BASE}/api/v1/driver/vehicles/"),
    req("Add Vehicle", "POST", f"{BASE}/api/v1/driver/vehicles/", body={
        "make_id": 1, "model_id": 1, "year": 2020, "plate_number": "AA-67890"
    }),
    req("Add Vehicle (Missing Fields)", "POST", f"{BASE}/api/v1/driver/vehicles/", body={}),
    req("Get Vehicle Detail", "GET", f"{BASE}/api/v1/driver/vehicles/{{{{vehicle_id}}}}"),
    req("Update Vehicle", "PUT", f"{BASE}/api/v1/driver/vehicles/{{{{vehicle_id}}}}", body={
        "make_id": 1, "model_id": 2, "year": 2022, "plate_number": "AA-11111"
    }),
    req("Delete Vehicle", "DELETE", f"{BASE}/api/v1/driver/vehicles/{{{{vehicle_id}}}}"),
    req("Delete Vehicle (Not Found)", "DELETE", f"{BASE}/api/v1/driver/vehicles/99999"),
])

driver_providers = folder("Provider Discovery", [
    req("Nearby Providers", "GET", f"{BASE}/api/v1/driver/providers/nearby",
        qs={"lat":"9.0192","lng":"38.7525","radius_km":"10"}),
    req("Nearby Providers (Rich Filters)", "GET", f"{BASE}/api/v1/driver/providers/nearby",
        qs={"lat":"9.0192","lng":"38.7525","is_online":"true","service_type_id":"1","min_rating":"4.0","sort_by":"rating"}),
    req("Nearby Providers (No Radius - All)", "GET", f"{BASE}/api/v1/driver/providers/nearby",
        qs={"lat":"9.0192","lng":"38.7525"}),
    req("Nearby Providers (Missing Coords)", "GET", f"{BASE}/api/v1/driver/providers/nearby"),
    req("Provider Detail", "GET", f"{BASE}/api/v1/driver/providers/{{{{provider_id}}}}"),
    req("Provider Detail (Not Found)", "GET", f"{BASE}/api/v1/driver/providers/99999"),
    req("Provider Spare Parts", "GET", f"{BASE}/api/v1/driver/providers/{{{{provider_id}}}}/spare-parts"),
    req("Provider Spare Parts (With Search)", "GET", f"{BASE}/api/v1/driver/providers/{{{{provider_id}}}}/spare-parts",
        qs={"search":"brake","category":"brake"}),
])

driver_requests = folder("Service Requests", [
    req("Create Emergency Request", "POST", f"{BASE}/api/v1/driver/requests/", body={
        "provider_id": "{{provider_id}}", "service_type_id": 1, "vehicle_id": "{{vehicle_id}}",
        "description": "Flat tire on Bole Road", "is_scheduled": False, "photo": "(select file)",
        "location": '{"lat": 9.0192, "lng": 38.7525, "address": "Bole Road, Addis Ababa"}'
    }, is_formdata=True),
    req("Create Scheduled Request", "POST", f"{BASE}/api/v1/driver/requests/", body={
        "provider_id": "{{provider_id}}", "service_type_id": 1, "vehicle_id": "{{vehicle_id}}",
        "description": "Regular maintenance", "is_scheduled": True,
        "scheduled_time": "2026-03-25T10:00:00Z",
        "location": {"lat": 9.0192, "lng": 38.7525, "address": "Bole Road"}
    }),
    req("Create Request (Provider Offline)", "POST", f"{BASE}/api/v1/driver/requests/", body={
        "provider_id": 99999, "service_type_id": 1, "description": "Test"
    }),
    req("List Active Requests", "GET", f"{BASE}/api/v1/driver/requests/",
        qs={"status_group": "active"}),
    req("List Request History", "GET", f"{BASE}/api/v1/driver/requests/",
        qs={"status_group": "history"}),
    req("Get Request Detail", "GET", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}"),
    req("Get Request Detail (Not Found)", "GET", f"{BASE}/api/v1/driver/requests/99999"),
    req("Track Request", "GET", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/tracking"),
    req("Cancel Request", "PATCH", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/cancel", body={
        "reason": "Found another provider"
    }),
    req("Cancel Request (Already Cancelled)", "PATCH", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/cancel", body={}),
    req("Rebook Request", "POST", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/rebook", body={
        "new_provider_id": "{{provider_id}}"
    }),
    req("Submit Review", "POST", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/reviews", body={
        "rating": 5, "tags": ["fast_service", "professional"], "comment": "Great service, very quick!"
    }),
    req("Submit Review (Invalid Rating)", "POST", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/reviews", body={
        "rating": 7, "comment": "Test"
    }),
    req("Submit Review (Duplicate)", "POST", f"{BASE}/api/v1/driver/requests/{{{{request_id}}}}/reviews", body={
        "rating": 4, "comment": "Duplicate attempt"
    }),
])

driver_ai = folder("AI Diagnostics", [
    req("Diagnose (With Vehicle)", "POST", f"{BASE}/api/v1/driver/ai/diagnose", body={
        "vehicle_id": "{{vehicle_id}}", "symptoms": "Engine makes clicking noise when starting, battery light is on"
    }),
    req("Diagnose (Without Vehicle)", "POST", f"{BASE}/api/v1/driver/ai/diagnose", body={
        "symptoms": "Car overheating on highway, steam from hood"
    }),
    req("Diagnose (Missing Symptoms)", "POST", f"{BASE}/api/v1/driver/ai/diagnose", body={}),
])

driver_favorites = folder("Favorites", [
    req("List Favorites", "GET", f"{BASE}/api/v1/driver/favorites/"),
    req("Add Favorite", "POST", f"{BASE}/api/v1/driver/favorites/", body={
        "provider_id": "{{provider_id}}"
    }),
    req("Add Favorite (Duplicate)", "POST", f"{BASE}/api/v1/driver/favorites/", body={
        "provider_id": "{{provider_id}}"
    }),
    req("Remove Favorite", "DELETE", f"{BASE}/api/v1/driver/favorites/{{{{provider_id}}}}"),
    req("Remove Favorite (Not Found)", "DELETE", f"{BASE}/api/v1/driver/favorites/99999"),
])

driver_notifications = folder("Notifications", [
    req("List Notifications", "GET", f"{BASE}/api/v1/driver/notifications/"),
    req("List Notifications (Unauthorized)", "GET", f"{BASE}/api/v1/driver/notifications/", auth="none"),
    req("Mark Notification Read", "PATCH", f"{BASE}/api/v1/driver/notifications/{{{{notification_id}}}}/read"),
    req("Mark All Read", "PATCH", f"{BASE}/api/v1/driver/notifications/read-all"),
])

driver_utils = folder("Utilities", [
    req("Get Upload URL", "POST", f"{BASE}/api/v1/driver/utils/upload-url", body={
        "file_name": "tire_photo.jpg", "content_type": "image/jpeg"
    }),
    req("Get Upload URL (Missing file_name)", "POST", f"{BASE}/api/v1/driver/utils/upload-url", body={}),
    req("Upload File Directly", "POST", f"{BASE}/api/v1/driver/utils/upload",
        body={"file": "(select file)"}, is_formdata=True,
        desc="Upload a file directly via multipart/form-data. Max 10MB. Types: JPEG, PNG, WebP, GIF, PDF."),
])

driver_support = folder("Support & Disputes", [
    req("List Support Threads", "GET", f"{BASE}/api/v1/driver/support/threads"),
    req("Create Support Thread", "POST", f"{BASE}/api/v1/driver/support/threads", body={
        "subject": "Overcharged for tire replacement",
        "message": "I was charged 5000 ETB but the price listed was 3000 ETB.",
        "request_id": "{{request_id}}"
    }),
    req("Create Thread (Missing Fields)", "POST", f"{BASE}/api/v1/driver/support/threads", body={}),
    req("Get Thread Messages", "GET", f"{BASE}/api/v1/driver/support/threads/{{{{thread_id}}}}/messages"),
    req("Send Thread Message", "POST", f"{BASE}/api/v1/driver/support/threads/{{{{thread_id}}}}/messages", body={
        "message": "Can you please review the invoice?"
    }),
])

# ══════════════════════════════════════════════════════════════════
# PROVIDER APP ENDPOINTS
# ══════════════════════════════════════════════════════════════════

prov_auth = folder("Authentication", [
    req("Register Provider (Valid)", "POST", f"{BASE}/api/v1/provider/auth/register", auth="none", body={
        "full_name": "Haile Gebrselassie", "phone_number": "+251922334455",
        "password": "ProviderPass99!", "service_category_ids": [1, 2]
    }, test_script=PROVIDER_LOGIN_TEST_SCRIPT),
    req("Register Provider (Missing Fields)", "POST", f"{BASE}/api/v1/provider/auth/register", auth="none", body={
        "phone_number": "+251922334455"
    }),
    req("Register Provider (Duplicate)", "POST", f"{BASE}/api/v1/provider/auth/register", auth="none", body={
        "full_name": "Haile G.", "phone_number": "+251922334455", "password": "ProviderPass99!"
    }),
    req("Login Provider (Valid)", "POST", f"{BASE}/api/v1/provider/auth/login", auth="none", body={
        "phone_number": "+251922334455", "password": "ProviderPass99!", "device_token": "fcm_token_test"
    }, test_script=PROVIDER_LOGIN_TEST_SCRIPT),
    req("Login Provider (Invalid Creds)", "POST", f"{BASE}/api/v1/provider/auth/login", auth="none", body={
        "phone_number": "+251922334455", "password": "WrongPass"
    }),
    req("Login Provider (Non-Provider Role)", "POST", f"{BASE}/api/v1/provider/auth/login", auth="none", body={
        "phone_number": "+251911223344", "password": "SecurePass123!"
    }),
    req("Technician Login (PIN)", "POST", f"{BASE}/api/v1/provider/auth/tech/login", auth="none", body={
        "phone_number": "+251933445566", "pin": "{{tech_pin}}"
    }, test_script=TECH_LOGIN_TEST_SCRIPT,
       desc="PIN-based login for technician sub-accounts. Returns JWT tokens."),
    req("Technician Login (Invalid PIN)", "POST", f"{BASE}/api/v1/provider/auth/tech/login", auth="none", body={
        "phone_number": "+251933445566", "pin": "000000"
    }),
])

prov_onboarding = folder("Onboarding", [
    req("Get Business Details", "GET", f"{BASE}/api/v1/provider/onboarding/business"),
    req("Step 2: Business Details", "PUT", f"{BASE}/api/v1/provider/onboarding/business", body={
        "business_name": "Haile Auto Repair", "tin_number": "TIN-0012345678",
        "service_categories": ["Towing Service", "Tire Change", "General Repair"]
    }),
    req("Get Location Details", "GET", f"{BASE}/api/v1/provider/onboarding/location"),
    req("Step 3: Location", "PUT", f"{BASE}/api/v1/provider/onboarding/location", body={
        "lat": 9.0192, "lng": 38.7525, "search_area": "Bole Sub-city, Addis Ababa",
        "specific_instructions": "Next to Bole Medhanialem Church, blue gate"
    }),
    req("Step 4: Submit Verification Docs", "POST", f"{BASE}/api/v1/provider/onboarding/submit-verification", body={
        "business_license": "(select file)",
        "tin_certificate": "(select file)",
        "owner_id_front": "(select file)"
    }, is_formdata=True),
])

prov_dashboard = folder("Dashboard", [
    req("Get Dashboard Metrics", "GET", f"{BASE}/api/v1/provider/dashboard/metrics"),
    req("Get Dashboard (Unauthorized)", "GET", f"{BASE}/api/v1/provider/dashboard/metrics", auth="none"),
])

prov_profile = folder("Profile & Availability", [
    req("Get Profile Settings", "GET", f"{BASE}/api/v1/provider/profile/settings"),
    req("Update Profile Settings", "PATCH", f"{BASE}/api/v1/provider/profile/settings", body={
        "public_phone": "+251922334455", "facebook_url": "https://facebook.com/haileauto",
        "telegram_channel": "https://t.me/haileauto",
        "address_instructions": "Blue gate, next to Bole Medhanialem",
        "gallery_images": "(select file)"
    }, is_formdata=True),
    req("Get Availability Status", "GET", f"{BASE}/api/v1/provider/profile/availability"),
    req("Go Online", "PATCH", f"{BASE}/api/v1/provider/profile/availability", body={
        "is_online": True
    }),
    req("Go Offline", "PATCH", f"{BASE}/api/v1/provider/profile/availability", body={
        "is_online": False
    }),
    req("Go Online (Missing Field)", "PATCH", f"{BASE}/api/v1/provider/profile/availability", body={}),
    req("Go Online (Expired Sub)", "PATCH", f"{BASE}/api/v1/provider/profile/availability", body={
        "is_online": True
    }, desc="Should return 402 if subscription expired"),
    req("Get Notification Preferences", "GET", f"{BASE}/api/v1/provider/profile/notification-preferences",
        desc="Get push notification preferences for the provider."),
    req("Update Notification Preferences", "PATCH", f"{BASE}/api/v1/provider/profile/notification-preferences", body={
        "new_job_alerts": True, "marketing_emails": False
    }, desc="Toggle individual notification channels."),
    req("Change Password", "POST", f"{BASE}/api/v1/provider/profile/change-password", body={
        "current_password": "ProviderPass99!", "new_password": "NewProviderPass88!"
    }),
    req("Change Password (Wrong Current)", "POST", f"{BASE}/api/v1/provider/profile/change-password", body={
        "current_password": "WrongPassword", "new_password": "NewProviderPass88!"
    }),
])

prov_services = folder("Service Catalog", [
    req("List Public Categories", "GET", f"{BASE}/api/v1/provider/services/categories", auth="none"),
    req("List Services", "GET", f"{BASE}/api/v1/provider/services/"),
    req("Add Custom Service", "POST", f"{BASE}/api/v1/provider/services/", body={
        "name": "AC Recharge", "base_price": 1500.00, "is_visible": True
    }),
    req("Add Service (Missing Name)", "POST", f"{BASE}/api/v1/provider/services/", body={
        "base_price": 500
    }),
    req("Get Service Detail", "GET", f"{BASE}/api/v1/provider/services/{{{{service_id}}}}"),
    req("Update Service Pricing", "PATCH", f"{BASE}/api/v1/provider/services/{{{{service_id}}}}", body={
        "base_price": 1800.00, "is_visible": True
    }),
    req("Hide Service", "PATCH", f"{BASE}/api/v1/provider/services/{{{{service_id}}}}", body={
        "is_visible": False
    }),
    req("Delete Service", "DELETE", f"{BASE}/api/v1/provider/services/{{{{service_id}}}}"),
])

prov_technicians = folder("Technician Management", [
    req("List Technicians", "GET", f"{BASE}/api/v1/provider/technicians/"),
    req("Add Technician", "POST", f"{BASE}/api/v1/provider/technicians/", body={
        "full_name": "Dawit Mengistu", "phone_number": "+251933445566",
        "assigned_vehicle_plate": "AA-99887", "specialties": ["towing", "electrician"],
        "photo": "(select file)"
    }, is_formdata=True),
    req("Get Technician", "GET", f"{BASE}/api/v1/provider/technicians/{{{{technician_id}}}}"),
    req("Update Technician", "PUT", f"{BASE}/api/v1/provider/technicians/{{{{technician_id}}}}", body={
        "full_name": "Dawit M.", "phone_number": "+251933445566",
        "specialties": ["towing","electrician","tire_change"], "is_active": True
    }),
    req("Delete Technician (Soft)", "DELETE", f"{BASE}/api/v1/provider/technicians/{{{{technician_id}}}}"),
])

prov_inventory = folder("Inventory", [
    req("List Inventory", "GET", f"{BASE}/api/v1/provider/inventory/"),
    req("List Inventory (Search)", "GET", f"{BASE}/api/v1/provider/inventory/",
        qs={"search":"brake","category":"brake"}),
    req("Add Spare Part", "POST", f"{BASE}/api/v1/provider/inventory/", body={
        "name": "Brake Pad Set (Toyota)", "price": 2500.00, "quantity": 15,
        "low_stock_threshold": 3, "description": "Front brake pads for Toyota Corolla"
    }),
    req("Get Spare Part", "GET", f"{BASE}/api/v1/provider/inventory/{{{{part_id}}}}"),
    req("Update Spare Part", "PUT", f"{BASE}/api/v1/provider/inventory/{{{{part_id}}}}", body={
        "name": "Brake Pad Set (Toyota)", "price": 2800.00, "quantity": 20
    }),
    req("Deduct Stock", "PATCH", f"{BASE}/api/v1/provider/inventory/{{{{part_id}}}}/deduct", body={
        "quantity": 2
    }),
    req("Deduct Stock (Insufficient)", "PATCH", f"{BASE}/api/v1/provider/inventory/{{{{part_id}}}}/deduct", body={
        "quantity": 9999
    }),
    req("Deduct Stock (Invalid Qty)", "PATCH", f"{BASE}/api/v1/provider/inventory/{{{{part_id}}}}/deduct", body={
        "quantity": 0
    }),
    req("Delete Spare Part", "DELETE", f"{BASE}/api/v1/provider/inventory/{{{{part_id}}}}"),
])

prov_jobs = folder("Job Queue", [
    req("List All Jobs", "GET", f"{BASE}/api/v1/provider/jobs/"),
    req("List Pending Jobs", "GET", f"{BASE}/api/v1/provider/jobs/",
        qs={"status": "PENDING"}),
    req("List Active Jobs", "GET", f"{BASE}/api/v1/provider/jobs/",
        qs={"status": "ACCEPTED,EN_ROUTE,ARRIVED,IN_PROGRESS"}),
    req("Accept Job", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/accept", body={
        "technician_id": "{{technician_id}}", "eta_minutes": 15
    }),
    req("Accept Job (Already Taken)", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/accept", body={
        "eta_minutes": 10
    }),
    req("Reject Job", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/reject", body={
        "reason": "Fully booked today"
    }),
    req("Update Status → EN_ROUTE", "PATCH", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/status", body={
        "status": "EN_ROUTE"
    }),
    req("Update Status → ARRIVED", "PATCH", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/status", body={
        "status": "ARRIVED"
    }),
    req("Update Status → IN_PROGRESS", "PATCH", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/status", body={
        "status": "IN_PROGRESS"
    }),
    req("Update Status (Invalid)", "PATCH", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/status", body={
        "status": "COMPLETED"
    }),
    req("Finalize Job", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/finalize", body={
        "total_amount_collected": 3500.00, "payment_method": "CASH",
        "internal_notes": "Replaced front brake pads, test drive OK"
    }),
    req("Finalize Job (Missing Amount)", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/finalize", body={
        "payment_method": "CASH"
    }),
    req("Create Quote for Job", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/quotes", body={
        "notes": "Engine oil depleted. Full replacement needed."
    }, desc="Create a new service quote for a job. Job must be in ARRIVED or DIAGNOSING status."),
])

prov_messages = folder("In-Job Messaging", [
    req("Get Messages", "GET", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/messages"),
    req("Send Message", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/messages", body={
        "content": "We are on our way, ETA 10 minutes"
    }),
    req("Send Message (Empty)", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/messages", body={
        "content": ""
    }),
    req("Send Message (Completed Job)", "POST", f"{BASE}/api/v1/provider/jobs/{{{{job_id}}}}/messages", body={
        "content": "Test"
    }, desc="Should fail if job is completed"),
])

prov_revenue = folder("Revenue", [
    req("List Transactions", "GET", f"{BASE}/api/v1/provider/revenue/transactions"),
    req("List Transactions (Date Filter)", "GET", f"{BASE}/api/v1/provider/revenue/transactions",
        qs={"date_from":"2026-03-01","date_to":"2026-03-31"}),
    req("List Transactions (Type Filter)", "GET", f"{BASE}/api/v1/provider/revenue/transactions",
        qs={"type":"WALK_IN"}),
    req("Log Walk-in Revenue", "POST", f"{BASE}/api/v1/provider/revenue/walk-in", body={
        "amount": 1200.00, "payment_method": "TELEBIRR", "service_provided": "Oil change",
        "technician_id": "{{technician_id}}"
    }),
    req("Log Walk-in (Missing Amount)", "POST", f"{BASE}/api/v1/provider/revenue/walk-in", body={
        "service_provided": "Tire change"
    }),
    req("Export CSV", "GET", f"{BASE}/api/v1/provider/revenue/export"),
    req("Export CSV (Date Range)", "GET", f"{BASE}/api/v1/provider/revenue/export",
        qs={"date_from":"2026-03-01","date_to":"2026-03-31"}),
])

prov_subscriptions = folder("Subscriptions", [
    req("Get Subscription Status", "GET", f"{BASE}/api/v1/provider/subscriptions/status"),
    req("Submit Payment Proof", "POST", f"{BASE}/api/v1/provider/subscriptions/submit-proof", body={
        "transaction_reference": "CBE-TXN-20260319-001",
        "receipt_image": "(select file)",
        "payment_method": "CBE"
    }, is_formdata=True),
    req("Submit Proof (Missing Ref)", "POST", f"{BASE}/api/v1/provider/subscriptions/submit-proof", body={
        "receipt_image": "(select file)"
    }, is_formdata=True),
    req("Initiate Gateway Payment", "POST", f"{BASE}/api/v1/provider/subscriptions/pay"),
])

prov_reviews = folder("Reviews", [
    req("List Reviews", "GET", f"{BASE}/api/v1/provider/reviews/"),
    req("Reply to Review", "POST", f"{BASE}/api/v1/provider/reviews/{{{{review_id}}}}/reply", body={
        "reply_message": "Thank you for your feedback! We're glad you had a great experience.",
        "mark_resolved": True
    }),
    req("Reply (Not Found)", "POST", f"{BASE}/api/v1/provider/reviews/99999/reply", body={
        "reply_message": "Test"
    }),
])

prov_notifications = folder("Notifications", [
    req("List Provider Notifications", "GET", f"{BASE}/api/v1/provider/notifications/"),
    req("Mark Notification Read", "PATCH", f"{BASE}/api/v1/provider/notifications/{{{{notification_id}}}}/read"),
    req("Mark All Notifications Read", "PATCH", f"{BASE}/api/v1/provider/notifications/read-all"),
])

prov_utils = folder("Utilities", [
    req("Get Upload URL", "POST", f"{BASE}/api/v1/provider/utils/upload-url", body={
        "file_name": "business_license.pdf", "content_type": "application/pdf"
    }),
    req("Get Upload URL (Missing Name)", "POST", f"{BASE}/api/v1/provider/utils/upload-url", body={}),
    req("Upload File Directly", "POST", f"{BASE}/api/v1/provider/utils/upload",
        body={"file": "(select file)"}, is_formdata=True,
        desc="Upload a file directly via multipart/form-data. Max 10MB. Types: JPEG, PNG, WebP, GIF, PDF."),
])

prov_support = folder("Support & Disputes", [
    req("List Support Threads", "GET", f"{BASE}/api/v1/provider/support/threads"),
    req("Create Support Thread", "POST", f"{BASE}/api/v1/provider/support/threads", body={
        "subject": "Payment not received for job #42",
        "message": "I completed the job but payment was not credited.",
        "request_id": "{{request_id}}"
    }),
    req("Get Thread Messages", "GET", f"{BASE}/api/v1/provider/support/threads/{{{{thread_id}}}}/messages"),
    req("Send Thread Message", "POST", f"{BASE}/api/v1/provider/support/threads/{{{{thread_id}}}}/messages", body={
        "message": "Attaching the completed work receipt."
    }),
    req("Resolve Thread", "POST", f"{BASE}/api/v1/provider/support/threads/{{{{thread_id}}}}/resolve", body={
        "resolution_notes": "Payment confirmed via Chapa transaction."
    }),
])

# ══════════════════════════════════════════════════════════════════
# QUOTE ENGINE ENDPOINTS
# ══════════════════════════════════════════════════════════════════

prov_quotes = folder("Quote Engine", [
    req("Get Quote Detail", "GET", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}",
        desc="Retrieve a quote with all its line items."),
    req("Add Line Item (Part)", "POST", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}/items", body={
        "item_type": "PART", "description": "5W-30 Motor Oil",
        "quantity": 2, "unit_price": "250.00", "spare_part_id": "{{part_id}}"
    }, desc="Add a spare part line item. Links to inventory for auto-deduction on approval."),
    req("Add Line Item (Labor)", "POST", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}/items", body={
        "item_type": "LABOR", "description": "Oil change labor",
        "quantity": 1, "unit_price": "250.00"
    }),
    req("Remove Line Item", "DELETE", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}/items/1",
        desc="Remove a line item from a DRAFT quote."),
    req("Submit Quote to Driver", "POST", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}/submit",
        desc="Submit DRAFT quote to driver. Changes status to SENT, job to QUOTE_PENDING."),
    req("Approve Quote (Driver)", "POST", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}/approve",
        auth=DRIVER_BEARER_AUTH,
        desc="Driver approves the quote. Inventory auto-deducted. Job moves to QUOTE_ACCEPTED."),
    req("Reject Quote (Driver)", "POST", f"{BASE}/api/v1/provider/quotes/{{{{quote_id}}}}/reject",
        auth=DRIVER_BEARER_AUTH, body={
        "rejection_reason": "Too expensive, will look for alternatives."
    }, desc="Driver rejects the quote. Provider can revise and resubmit."),
], desc="Create itemized quotes with parts/labor, submit for driver approval, auto-deduct inventory.")

# ══════════════════════════════════════════════════════════════════
# TECHNICIAN APP ENDPOINTS
# ══════════════════════════════════════════════════════════════════

tech_app = folder("🔧 Technician App", [
    req("Technician Profile", "GET", f"{BASE}/api/v1/provider/tech/profile",
        desc="Get the authenticated technician's profile, skills, and parent provider info."),
    req("Active Job Queue", "GET", f"{BASE}/api/v1/provider/tech/jobs",
        desc="List active jobs assigned to this technician. Default: only ACTIVE statuses (excludes COMPLETED/CANCELLED)."),
    req("Active Jobs (Filtered by Status)", "GET", f"{BASE}/api/v1/provider/tech/jobs",
        qs={"status": "ARRIVED,DIAGNOSING"},
        desc="Filter by comma-separated statuses: ACCEPTED, EN_ROUTE, ARRIVED, DIAGNOSING, QUOTE_PENDING, QUOTE_ACCEPTED, IN_PROGRESS."),
    req("Job History", "GET", f"{BASE}/api/v1/provider/tech/jobs/history",
        qs={"days": "30"},
        desc="List completed jobs in the last N days. Returns period_days, total_completed, and job array."),
    req("Update Status → EN_ROUTE", "PATCH", f"{BASE}/api/v1/provider/tech/jobs/{{{{job_id}}}}/status", body={
        "status": "EN_ROUTE"
    }, desc="Technician is en route to the driver's location. Transition: ACCEPTED → EN_ROUTE."),
    req("Update Status → ARRIVED", "PATCH", f"{BASE}/api/v1/provider/tech/jobs/{{{{job_id}}}}/status", body={
        "status": "ARRIVED"
    }, desc="Technician has arrived at the driver's location. Transition: EN_ROUTE → ARRIVED."),
    req("Update Status → DIAGNOSING", "PATCH", f"{BASE}/api/v1/provider/tech/jobs/{{{{job_id}}}}/status", body={
        "status": "DIAGNOSING"
    }, desc="Technician starts diagnosing the vehicle. Transition: ARRIVED → DIAGNOSING."),
    req("Update Status → IN_PROGRESS", "PATCH", f"{BASE}/api/v1/provider/tech/jobs/{{{{job_id}}}}/status", body={
        "status": "IN_PROGRESS"
    }, desc="Technician starts repair work. Transition: DIAGNOSING/QUOTE_ACCEPTED → IN_PROGRESS."),
    req("Update Status → COMPLETED", "PATCH", f"{BASE}/api/v1/provider/tech/jobs/{{{{job_id}}}}/status", body={
        "status": "COMPLETED"
    }, desc="Technician marks the job as done. Transition: IN_PROGRESS → COMPLETED."),
], auth=TECH_BEARER_AUTH,
   desc="Endpoints for the technician mobile sub-app. Requires Technician JWT from tech/login.\n\n"
        "**Full Status Flow:**\n"
        "ACCEPTED → EN_ROUTE → ARRIVED → DIAGNOSING → (Quote Flow) → IN_PROGRESS → COMPLETED\n\n"
        "**Test Credentials:**\n"
        "Phone: +251999888003 | PIN: 123456")

# ══════════════════════════════════════════════════════════════════
# ANALYTICS ENDPOINTS
# ══════════════════════════════════════════════════════════════════

prov_analytics = folder("Analytics", [
    req("Revenue Breakdown", "GET", f"{BASE}/api/v1/provider/analytics/revenue",
        desc="Revenue breakdown by payment method and daily trends."),
    req("Revenue Breakdown (30d)", "GET", f"{BASE}/api/v1/provider/analytics/revenue",
        qs={"period": "30d"}),
    req("Top Selling Parts", "GET", f"{BASE}/api/v1/provider/analytics/top-parts",
        desc="Most frequently sold spare parts via quote engine."),
    req("Top Parts (Limit 5)", "GET", f"{BASE}/api/v1/provider/analytics/top-parts",
        qs={"limit": "5"}),
    req("Technician Performance", "GET", f"{BASE}/api/v1/provider/analytics/technicians",
        desc="Performance metrics for all technicians: jobs completed, approval rate, revenue."),
], desc="Business intelligence endpoints for provider dashboards.")

# ══════════════════════════════════════════════════════════════════
# BUILD COLLECTION
# ══════════════════════════════════════════════════════════════════

collection = {
    "info": {
        "_postman_id": _id(),
        "name": "RoadHero API v1 — Complete Collection",
        "description": "Exhaustive API collection covering all Driver App and Provider Web App endpoints.\n\n"
                       "**How tokens work:**\n"
                       "1. Run a Login or Register request\n"
                       "2. Tokens are auto-saved to collection variables\n"
                       "3. All other requests inherit Bearer auth automatically\n\n"
                       "Driver endpoints use `access_token`, Provider endpoints use `provider_access_token`.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "item": [
        folder("🚗 Driver App", [
            driver_meta, driver_auth, driver_profile, driver_vehicles,
            driver_providers, driver_requests, driver_ai, driver_favorites,
            driver_notifications, driver_utils, driver_support,
        ], "All driver-facing endpoints under /api/v1/driver/", auth=DRIVER_BEARER_AUTH),
        folder("🔧 Provider Web App", [
            prov_auth, prov_onboarding, prov_dashboard, prov_profile,
            prov_services, prov_technicians, prov_inventory, prov_jobs,
            prov_messages, prov_revenue, prov_subscriptions, prov_reviews,
            prov_notifications, prov_utils, prov_support,
            prov_quotes, prov_analytics,
        ], "All provider-facing endpoints under /api/v1/provider/", auth=PROVIDER_BEARER_AUTH),
        tech_app,
    ],
    "variable": [
        {"key": "base_url", "value": "https://roadhero.online", "type": "string"},
        {"key": "access_token", "value": "", "type": "string"},
        {"key": "refresh_token", "value": "", "type": "string"},
        {"key": "provider_access_token", "value": "", "type": "string"},
        {"key": "provider_refresh_token", "value": "", "type": "string"},
        {"key": "tech_access_token", "value": "", "type": "string"},
        {"key": "tech_refresh_token", "value": "", "type": "string"},
        {"key": "tech_pin", "value": "", "type": "string"},
        {"key": "otp_code", "value": "", "type": "string"},
        {"key": "vehicle_id", "value": "1", "type": "string"},
        {"key": "provider_id", "value": "1", "type": "string"},
        {"key": "request_id", "value": "1", "type": "string"},
        {"key": "notification_id", "value": "1", "type": "string"},
        {"key": "job_id", "value": "1", "type": "string"},
        {"key": "technician_id", "value": "1", "type": "string"},
        {"key": "service_id", "value": "1", "type": "string"},
        {"key": "part_id", "value": "1", "type": "string"},
        {"key": "review_id", "value": "1", "type": "string"},
        {"key": "quote_id", "value": "1", "type": "string"},
        {"key": "thread_id", "value": "1", "type": "string"},
    ],
}

environment = {
    "id": _id(),
    "name": "RoadHero Production",
    "values": [
        {"key":"base_url","value":"https://roadhero.online","enabled":True,"type":"default"},
        {"key":"access_token","value":"","enabled":True,"type":"secret"},
        {"key":"refresh_token","value":"","enabled":True,"type":"secret"},
        {"key":"provider_access_token","value":"","enabled":True,"type":"secret"},
        {"key":"provider_refresh_token","value":"","enabled":True,"type":"secret"},
        {"key":"tech_access_token","value":"","enabled":True,"type":"secret"},
        {"key":"tech_refresh_token","value":"","enabled":True,"type":"secret"},
        {"key":"tech_pin","value":"","enabled":True,"type":"default"},
        {"key":"otp_code","value":"","enabled":True,"type":"default"},
        {"key":"vehicle_id","value":"1","enabled":True,"type":"default"},
        {"key":"provider_id","value":"1","enabled":True,"type":"default"},
        {"key":"request_id","value":"1","enabled":True,"type":"default"},
        {"key":"notification_id","value":"1","enabled":True,"type":"default"},
        {"key":"job_id","value":"1","enabled":True,"type":"default"},
        {"key":"technician_id","value":"1","enabled":True,"type":"default"},
        {"key":"service_id","value":"1","enabled":True,"type":"default"},
        {"key":"part_id","value":"1","enabled":True,"type":"default"},
        {"key":"review_id","value":"1","enabled":True,"type":"default"},
        {"key":"quote_id","value":"1","enabled":True,"type":"default"},
        {"key":"thread_id","value":"1","enabled":True,"type":"default"},
    ],
    "_postman_variable_scope": "environment",
    "_postman_exported_at": "2026-04-30T06:00:00.000Z",
    "_postman_exported_using": "RoadHero Generator Script",
}

# Write files
os.makedirs(os.path.dirname(os.path.abspath(__file__)), exist_ok=True)
base_dir = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(base_dir, "RoadHero_API.postman_collection.json"), "w") as f:
    json.dump(collection, f, indent=2)

with open(os.path.join(base_dir, "RoadHero_API.postman_environment.json"), "w") as f:
    json.dump(environment, f, indent=2)

# Count requests
def count_requests(items):
    c = 0
    for item in items:
        if "item" in item:
            c += count_requests(item["item"])
        else:
            c += 1
    return c

total = count_requests(collection["item"])
print(f"✅ Generated {total} requests in Postman collection.")
print(f"📁 Files written to: {base_dir}/")
print(f"   - RoadHero_API.postman_collection.json")
print(f"   - RoadHero_API.postman_environment.json")
print(f"\n🔑 Token auto-save enabled on:")
print(f"   - Driver: Login, Register, Verify OTP, Refresh Token")
print(f"   - Provider: Login, Register")
print(f"\n🔐 Auth inheritance:")
print(f"   - 🚗 Driver App folder → Bearer {{access_token}}")
print(f"   - 🔧 Provider App folder → Bearer {{provider_access_token}}")
