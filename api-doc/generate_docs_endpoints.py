#!/usr/bin/env python3
"""Generate endpoint documentation HTML pages."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_docs import page, endpoint_block, write_page

R = "../"  # root path from endpoints/

def ep(eid, method, url, desc, perms, headers=None, params=None, body=None, fields=None, success="", error=""):
    return endpoint_block(eid, method, url, desc, perms, headers or [], params or [], body, fields or [], success, error)

AUTH_H = [("Authorization", "Bearer {access_token}", True), ("Content-Type", "application/json", True)]
AUTH_MULTI_H = [("Authorization", "Bearer {access_token}", True), ("Content-Type", "multipart/form-data", True)]
PROV_H = [("Authorization", "Bearer {provider_access_token}", True), ("Content-Type", "application/json", True)]
PROV_MULTI_H = [("Authorization", "Bearer {provider_access_token}", True), ("Content-Type", "multipart/form-data", True)]
PUB_H = [("Content-Type", "application/json", False)]

print("🔨 Building endpoint pages...\n")

# ════════════════════════════════════════════════════════════════
# DRIVER META
# ════════════════════════════════════════════════════════════════
write_page("driver-meta.html", page("Meta & Reference Data", "endpoints/driver-meta.html", '''
<div class="page-header"><h1><i data-lucide="database" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-primary);"></i> Meta & Reference Data</h1>
<p class="subtitle">Public endpoints for populating dropdowns. No authentication required.</p></div>
''' + ep("get-makes", "GET", "/api/v1/driver/meta/vehicle-makes", "List all vehicle makes for dropdown population.", ["Public"],
    success='{ "status": "success", "data": [{ "id": 1, "name": "Toyota" }, { "id": 2, "name": "Nissan" }, ...] }')
+ ep("get-models", "GET", "/api/v1/driver/meta/vehicle-makes/{make_id}/models", "List all models for a specific make.", ["Public"],
    params=[("make_id", "integer", "Car make ID (path param)", True)],
    success='{ "status": "success", "data": [{ "id": 1, "name": "Corolla" }, { "id": 2, "name": "Camry" }, ...] }',
    error='{ "status": "error", "message": "Make not found.", "error_code": "NOT_FOUND" }')
+ ep("get-services", "GET", "/api/v1/driver/meta/service-types", "List all available service categories.", ["Public"],
    success='{ "status": "success", "data": [{ "id": 1, "name": "Towing Service", "description": "..." }, ...] }'),
R), True)

# ════════════════════════════════════════════════════════════════
# DRIVER AUTH
# ════════════════════════════════════════════════════════════════
write_page("driver-auth.html", page("Driver Authentication", "endpoints/driver-auth.html", '''
<div class="page-header"><h1><i data-lucide="key-round" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Driver Authentication</h1>
<p class="subtitle">7 endpoints for driver registration, login, OTP verification, and password management.</p></div>
''' + ep("register", "POST", "/api/v1/driver/auth/register", "Register a new driver account. Sends OTP to phone.", [],
    headers=PUB_H,
    body={"phone_number":"+251911223344","full_name":"Abebe Kebede","password":"SecurePass123!","vehicle":{"make_id":1,"model_id":1,"plate_number":"AA-12345"}},
    fields=[("phone_number","string","Ethiopian phone (+251...)",True),("full_name","string","Driver full name",True),("password","string","Min 8 chars",True),("vehicle","object","Optional vehicle to register",False)],
    success='{ "status": "success", "message": "OTP sent.", "data": { "user_id": 1, "debug_code": "123456" } }',
    error='{ "status": "error", "message": "Phone number already registered.", "error_code": "PHONE_EXISTS" }')

+ ep("verify-otp", "POST", "/api/v1/driver/auth/verify-otp", "Verify OTP code sent during registration.", [],
    headers=PUB_H,
    body={"phone_number":"+251911223344","otp":"123456"},
    fields=[("phone_number","string","Phone used during registration",True),("otp","string","6-digit OTP code",True)],
    success='{ "status": "success", "message": "Phone verified." }',
    error='{ "status": "error", "message": "Invalid or expired OTP.", "error_code": "INVALID_OTP" }')

+ ep("login", "POST", "/api/v1/driver/auth/login", "Authenticate and receive JWT tokens.", [],
    headers=PUB_H,
    body={"phone_number":"+251911223344","password":"SecurePass123!"},
    fields=[("phone_number","string","Registered phone number",True),("password","string","Account password",True)],
    success='{ "status": "success", "data": { "token": "eyJ...", "refresh": "eyJ...", "user": { "id": 1, "full_name": "Abebe", "role": "DRIVER" } } }',
    error='{ "status": "error", "message": "Invalid credentials.", "error_code": "INVALID_CREDENTIALS" }')

+ ep("logout", "POST", "/api/v1/driver/auth/logout", "Blacklist the refresh token to log out.", ["Authenticated"],
    headers=AUTH_H,
    body={"refresh":"eyJ_refresh_token..."},
    fields=[("refresh","string","Refresh token to blacklist",True)],
    success='{ "status": "success", "message": "Logged out." }')

+ ep("refresh", "POST", "/api/v1/driver/auth/token/refresh/", "Get a new access token using refresh token.", [],
    headers=PUB_H,
    body={"refresh":"eyJ_refresh_token..."},
    fields=[("refresh","string","Valid refresh token",True)],
    success='{ "status": "success", "data": { "access": "eyJ_new_access..." } }')

+ ep("forgot-pw", "POST", "/api/v1/driver/auth/forgot-password", "Request password reset OTP.", [],
    headers=PUB_H,
    body={"phone_number":"+251911223344"},
    fields=[("phone_number","string","Registered phone number",True)],
    success='{ "status": "success", "message": "Reset OTP sent.", "data": { "debug_code": "654321" } }')

+ ep("reset-pw", "POST", "/api/v1/driver/auth/reset-password", "Reset password using OTP.", [],
    headers=PUB_H,
    body={"phone_number":"+251911223344","otp":"654321","new_password":"NewSecure456!"},
    fields=[("phone_number","string","Phone number",True),("otp","string","Reset OTP",True),("new_password","string","New password (min 8 chars)",True)],
    success='{ "status": "success", "message": "Password reset successful." }',
    error='{ "status": "error", "message": "Invalid OTP.", "error_code": "INVALID_OTP" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# DRIVER PROFILE
# ════════════════════════════════════════════════════════════════
write_page("driver-profile.html", page("Driver Profile & Settings", "endpoints/driver-profile.html", '''
<div class="page-header"><h1><i data-lucide="user" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Profile & Settings</h1>
<p class="subtitle">Manage driver profile, app settings, and payment methods.</p></div>
''' + ep("get-profile", "GET", "/api/v1/driver/users/me", "Get current driver profile.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": { "id": 1, "phone_number": "+251911223344", "full_name": "Abebe", "role": "DRIVER", "is_verified": true, "language": "EN", "vehicles": [...] } }')
+ ep("update-profile", "PUT", "/api/v1/driver/users/me", "Update driver profile fields.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"full_name":"Abebe K.","email":"abebe@example.com","language":"AM"},
    fields=[("full_name","string","Updated name",False),("email","string","Email address",False),("language","string","EN or AM",False)],
    success='{ "status": "success", "data": { "id": 1, "full_name": "Abebe K.", "email": "abebe@example.com", "language": "AM" } }')
+ ep("get-settings", "GET", "/api/v1/driver/users/me/settings", "Get current app settings.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": { "language": "EN", "push_notifications": true } }')
+ ep("update-settings", "PATCH", "/api/v1/driver/users/me/settings", "Update app settings.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"language":"AM","push_notifications":False},
    fields=[("language","string","EN or AM",False),("push_notifications","boolean","Enable/disable push",False)],
    success='{ "status": "success", "data": { "language": "AM", "push_notifications": false } }')
+ ep("list-payments", "GET", "/api/v1/driver/users/me/payment-methods", "List saved payment methods.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": [{ "id": 1, "type": "CASH", "is_default": true }, { "id": 2, "type": "TELEBIRR", "account": "+251911***44" }] }')
+ ep("telebirr-init", "POST", "/api/v1/driver/users/me/payment-methods/telebirr/initiate", "Start Telebirr account linking.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"phone_number":"+251911223344"},
    fields=[("phone_number","string","Telebirr phone number",True)]),
R), True)

# ════════════════════════════════════════════════════════════════
# DRIVER VEHICLES
# ════════════════════════════════════════════════════════════════
write_page("driver-vehicles.html", page("Driver Vehicles", "endpoints/driver-vehicles.html", '''
<div class="page-header"><h1><i data-lucide="car" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Vehicles</h1>
<p class="subtitle">Manage driver vehicles. Used for service request context and AI diagnostics.</p></div>
''' + ep("list-vehicles", "GET", "/api/v1/driver/vehicles/", "List all vehicles owned by the driver.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": [{ "id": 1, "make": "Toyota", "model": "Corolla", "year": 2020, "plate_number": "AA-12345" }] }')
+ ep("add-vehicle", "POST", "/api/v1/driver/vehicles/", "Add a new vehicle.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"make_id":1,"model_id":1,"year":2020,"plate_number":"AA-67890"},
    fields=[("make_id","integer","Car make ID from /meta/vehicle-makes",True),("model_id","integer","Model ID from /meta/vehicle-makes/{id}/models",True),("year","integer","Manufacturing year",False),("plate_number","string","License plate number",False)],
    success='{ "status": "success", "data": { "id": 2, "make": "Toyota", "model": "Corolla", ... } }')
+ ep("vehicle-detail", "GET", "/api/v1/driver/vehicles/{id}", "Get, update, or delete a vehicle.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": { "id": 1, "make": "Toyota", "model": "Corolla", "year": 2020, "plate_number": "AA-12345" } }',
    error='{ "status": "error", "message": "Vehicle not found.", "error_code": "NOT_FOUND" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# DRIVER PROVIDERS
# ════════════════════════════════════════════════════════════════
write_page("driver-providers.html", page("Provider Discovery", "endpoints/driver-providers.html", '''
<div class="page-header"><h1><i data-lucide="search" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Provider Discovery</h1>
<p class="subtitle">Search nearby providers, view details, and browse spare parts.</p></div>
''' + ep("nearby", "GET", "/api/v1/driver/providers/nearby", "Find nearby service providers with rich filtering. If radius_km is omitted, returns all approved providers.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    params=[("lat","float","Latitude",True),("lng","float","Longitude",True),("radius_km","float","Search radius. Omit = all",False),("is_online","boolean","Filter by online",False),("service_type_id","integer","Filter by category",False),("min_rating","float","Minimum rating",False),("is_verified","boolean","Must be true",False),("search","string","Search query",False),("sort_by","string","distance|rating|name",False),("limit","integer","Max results",False)],
    success='{ "status": "success", "data": { "count": 1, "results": [{ "provider_id": 5, "business_name": "Haile Auto", "rating": 4.8, "distance_km": 1.2, "is_online": true, "services": [...] }] } }')
+ ep("provider-detail", "GET", "/api/v1/driver/providers/{id}", "Get detailed provider profile.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": { "id": 5, "business_name": "Haile Auto", "rating_avg": 4.8, "services": [...], "gallery": [...] } }')
+ ep("provider-parts", "GET", "/api/v1/driver/providers/{id}/spare-parts", "Browse provider spare parts.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    params=[("search","string","Search by name",False),("category","string","Filter by category",False)],
    success='{ "status": "success", "data": [{ "id": 1, "name": "Brake Pad Set (Toyota)", "price": 2500.00, "quantity": 15 }] }'),
R), True)

# ════════════════════════════════════════════════════════════════
# DRIVER REQUESTS
# ════════════════════════════════════════════════════════════════
write_page("driver-requests.html", page("Service Requests", "endpoints/driver-requests.html", '''
<div class="page-header"><h1><i data-lucide="clipboard-list" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Service Requests</h1>
<p class="subtitle">Create, track, cancel, rebook, and review service requests.</p></div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>State Machine:</strong> PENDING → ACCEPTED → EN_ROUTE → ARRIVED → IN_PROGRESS → COMPLETED (or CANCELLED/REJECTED)</p>
</div></div>
''' + ep("create-request", "POST", "/api/v1/driver/requests/", "Create a new emergency or scheduled service request. Supports multipart/form-data for photo uploads.", ["Authenticated", "Driver"],
    headers=AUTH_MULTI_H,
    body={"provider_id":5,"service_type_id":1,"vehicle_id":1,"description":"Flat tire on Bole Road","is_scheduled":False,"photo":"(binary file data)","location":{"lat":9.0192,"lng":38.7525,"address":"Bole Road, Addis Ababa"}},
    fields=[("provider_id","integer","Target provider ID",True),("service_type_id","integer","Service category ID",True),("vehicle_id","integer","Driver's vehicle ID",False),("description","string","Issue description",False),("photo","file","Incident photo upload",False),("is_scheduled","boolean","False=emergency, True=scheduled",True),("scheduled_time","datetime","Required if is_scheduled=true",False),("location","object","lat, lng, address",True)],
    success='{ "status": "success", "data": { "request_id": 42, "status": "PENDING" } }',
    error='{ "status": "error", "message": "Provider is offline.", "error_code": "PROVIDER_OFFLINE" }')
+ ep("list-requests", "GET", "/api/v1/driver/requests/", "List service requests with optional filtering.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    params=[("status_group","string","active or history",False)],
    success='{ "status": "success", "data": [{ "id": 42, "status": "PENDING", "provider_name": "Haile Auto", ... }] }')
+ ep("request-detail", "GET", "/api/v1/driver/requests/{id}", "Get detailed request info with provider phone.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": { "id": 42, "status": "ACCEPTED", "provider": { "id": 5, "business_name": "Haile Auto", "phone": "+251922334455" }, "service_type": "Towing", "location": { "lat": 9.0192, "lng": 38.7525 }, "vehicle": { "make": "Toyota", "model": "Corolla" }, "created_at": "2026-04-17T12:00:00Z" } }',
    error='{ "status": "error", "message": "Request not found.", "error_code": "NOT_FOUND" }')
+ ep("track-request", "GET", "/api/v1/driver/requests/{id}/tracking", "Get live tracking data (polling).", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "data": { "provider_lat": 9.02, "provider_lng": 38.76, "eta_minutes": 8, "status": "ON_THE_WAY" } }')
+ ep("cancel-request", "PATCH", "/api/v1/driver/requests/{id}/cancel", "Cancel a pending request.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"reason":"Found another provider"},
    fields=[("reason","string","Cancellation reason",False)],
    success='{ "status": "success", "message": "Request cancelled.", "data": { "id": 42, "status": "CANCELLED" } }',
    error='{ "status": "error", "message": "Cannot cancel an ongoing request.", "error_code": "CANNOT_CANCEL_ONGOING" }')
+ ep("rebook", "POST", "/api/v1/driver/requests/{id}/rebook", "Rebook a cancelled/rejected request with new provider.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"new_provider_id":8},
    fields=[("new_provider_id","integer","New provider ID",True)],
    success='{ "status": "success", "data": { "request_id": 43, "status": "PENDING" } }')
+ ep("submit-review", "POST", "/api/v1/driver/requests/{id}/reviews", "Submit review for a completed request. Provider receives a push notification.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"rating":5,"tags":["fast_service","professional"],"comment":"Great service!"},
    fields=[("rating","integer","1-5 star rating",True),("tags","array","Review tags (e.g. fast_service, professional, friendly)",False),("comment","string","Text comment",False)],
    success='{ "status": "success", "data": { "id": 1, "rating": 5, "tags": ["fast_service", "professional"], "comment": "Great service!" } }',
    error='{ "status": "error", "message": "Already reviewed.", "error_code": "REVIEW_ALREADY_EXISTS" }')

+ '<h2>Payments</h2>'
+ '<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>'
+ '<p><strong>Payment Flow:</strong> After a job is COMPLETED, the driver pays via Chapa (online) or confirms manual/cash payment. Both parties receive push notifications on status change.</p>'
+ '</div></div>'
+ ep("pay-chapa", "POST", "/api/v1/driver/requests/{id}/pay/chapa", "Initiate Chapa online payment for a completed service request. Returns a checkout URL to redirect the driver.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"amount":3500.00,"callback_url":"https://roadhero.online/api/v1/webhooks/chapa","return_url":"roadhero://payment-complete"},
    fields=[("amount","decimal","Payment amount in ETB. Falls back to job total if omitted.",False),("callback_url","string","Webhook URL for Chapa to call on completion. Defaults to server webhook.",False),("return_url","string","Deep link or URL to redirect user after payment.",False)],
    success='{ "status": "success", "data": { "checkout_url": "https://checkout.chapa.co/checkout/payment/abc123", "tx_ref": "RHDRV-uuid-here", "payment_id": 1 } }',
    error='{ "status": "error", "message": "Payment already completed.", "error_code": "CONFLICT" }')
+ ep("pay-manual", "POST", "/api/v1/driver/requests/{id}/pay/manual", "Confirm manual/cash payment for a completed service request. Notifies the provider.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"amount":3500.00},
    fields=[("amount","decimal","Payment amount in ETB. Falls back to job total if omitted.",False)],
    success='{ "status": "success", "message": "Manual payment confirmed.", "data": { "payment_id": 1, "status": "COMPLETED" } }',
    error='{ "status": "error", "message": "Completed request not found.", "error_code": "NOT_FOUND" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# DRIVER MISC (AI, Favorites, Notifications, Utils)
# ════════════════════════════════════════════════════════════════
write_page("driver-misc.html", page("AI, Favorites, Notifications & Utils", "endpoints/driver-misc.html", '''
<div class="page-header"><h1><i data-lucide="puzzle" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> AI, Favorites, Notifications & Utilities</h1>
<p class="subtitle">AI diagnostics, favorite providers, notifications, and file upload utilities.</p></div>
<h2>AI Diagnostics</h2>
''' + ep("ai-diagnose", "POST", "/api/v1/driver/ai/diagnose", "AI-powered vehicle symptom analysis.", ["Authenticated"],
    headers=AUTH_H,
    body={"vehicle_id":1,"symptoms":"Engine clicking noise, battery light on"},
    fields=[("vehicle_id","integer","Optional vehicle for context",False),("symptoms","string","Symptom description",True)],
    success='{ "status": "success", "data": { "issue_identified": "Battery failure", "severity": "Critical", "guidance_steps": ["..."], "requires_mechanic": true, "recommended_service_type_id": 3 } }')
+ '<h2>Favorites</h2>'
+ ep("list-favs", "GET", "/api/v1/driver/favorites/", "List favorite providers.", ["Authenticated", "Driver"], headers=AUTH_H,
    success='{ "status": "success", "data": [{ "id": 5, "business_name": "Haile Auto Repair", "rating": 4.8, "is_online": true }] }')
+ ep("add-fav", "POST", "/api/v1/driver/favorites/", "Add provider to favorites.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"provider_id":5},
    fields=[("provider_id","integer","Provider ID",True)],
    success='{ "status": "success", "message": "Provider added to favorites." }',
    error='{ "status": "error", "message": "Already in favorites.", "error_code": "CONFLICT" }')
+ ep("remove-fav", "DELETE", "/api/v1/driver/favorites/{provider_id}", "Remove from favorites.", ["Authenticated", "Driver"], headers=AUTH_H,
    success='{ "status": "success", "message": "Provider removed from favorites." }',
    error='{ "status": "error", "message": "Provider not in favorites.", "error_code": "NOT_FOUND" }')
+ '<h2>Notifications</h2>'
+ '<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>'
+ '<p><strong>Notification Types:</strong> <code>SERVICE_REQUEST</code>, <code>REVIEW</code>, <code>CHAT</code>, <code>PAYMENT</code>, <code>DISPUTE</code>, <code>JOB_UPDATE</code>, <code>SUBSCRIPTION</code>, <code>SYSTEM</code></p>'
+ '</div></div>'
+ ep("list-notifs", "GET", "/api/v1/driver/notifications/", "List notifications (paginated).", ["Authenticated"], headers=AUTH_H,
    params=[("page","integer","Page number (default 1)",False)],
    success='{ "status": "success", "data": { "count": 12, "next": "?page=2", "results": [{ "id": 1, "title": "Request Accepted", "message": "Haile Auto accepted your request", "notification_type": "SERVICE_REQUEST", "is_read": false, "created_at": "2026-04-17T12:00:00Z" }] } }')
+ ep("mark-read", "PATCH", "/api/v1/driver/notifications/{id}/read", "Mark single notification as read.", ["Authenticated"], headers=AUTH_H,
    success='{ "status": "success", "message": "Notification marked as read." }')
+ ep("mark-all-read", "PATCH", "/api/v1/driver/notifications/read-all", "Mark all notifications as read.", ["Authenticated"], headers=AUTH_H,
    success='{ "status": "success", "message": "5 notifications marked as read." }')
+ '<h2>Utilities</h2>'
+ ep("upload-url", "POST", "/api/v1/driver/utils/upload-url", "Get presigned S3 upload URL.", ["Authenticated"],
    headers=AUTH_H,
    body={"file_name":"tire_photo.jpg","content_type":"image/jpeg"},
    fields=[("file_name","string","File name",True),("content_type","string","MIME type",False)],
    success='{ "status": "success", "data": { "upload_url": "https://s3.amazonaws.com/...", "final_file_url": "https://cdn.roadhero.et/..." } }')
+ ep("upload-direct", "POST", "/api/v1/driver/utils/upload", "Upload a file directly (multipart/form-data). Max 10MB. Allowed: JPEG, PNG, WebP, GIF, PDF.", ["Authenticated"],
    headers=[("Authorization","Bearer {access_token}",True),("Content-Type","multipart/form-data",True)],
    body={"file":"(binary file data)"},
    fields=[("file","file","The file to upload (multipart field)",True)],
    success='{ "status": "success", "data": { "file_url": "https://roadhero-bucket.s3.eu-west-1.amazonaws.com/driver-uploads/abc123.jpg" } }',
    error='{ "status": "error", "message": "File too large. Maximum size is 10MB.", "error_code": "VALIDATION_ERROR" }'),
R), True)

print("  ✅ Driver endpoint pages complete\n")

# ════════════════════════════════════════════════════════════════
# PROVIDER AUTH + ONBOARDING
# ════════════════════════════════════════════════════════════════
write_page("provider-auth.html", page("Provider Auth & Onboarding", "endpoints/provider-auth.html", '''
<div class="page-header"><h1><i data-lucide="lock-keyhole" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Provider Auth & Onboarding</h1>
<p class="subtitle">Registration, login, and multi-step onboarding for service providers.</p></div>
<h2>Authentication</h2>
''' + ep("prov-register", "POST", "/api/v1/provider/auth/register", "Register a new provider account.", [],
    headers=PUB_H,
    body={"full_name":"Haile G.","phone_number":"+251922334455","password":"ProviderPass99!","service_category_ids":[1,2]},
    fields=[("full_name","string","Business owner name",True),("phone_number","string","Ethiopian phone",True),("password","string","Min 8 chars",True),("service_category_ids","array","List of Category IDs",False)],
    success='{ "status": "success", "data": { "token": "eyJ...", "refresh": "eyJ...", "user": { "id": 5, "role": "SERVICE_PROVIDER" } } }')
+ ep("prov-login", "POST", "/api/v1/provider/auth/login", "Provider login.", [],
    headers=PUB_H,
    body={"phone_number":"+251922334455","password":"ProviderPass99!","device_token":"fcm_token_xyz"},
    fields=[("phone_number","string","Phone number",True),("password","string","Password",True),("device_token","string","FCM token",False)],
    success='{ "status": "success", "data": { "token": "eyJ...", "refresh": "eyJ...", "user": { "id": 5, "role": "SERVICE_PROVIDER", "business_name": "Haile Auto" } } }',
    error='{ "status": "error", "message": "Not a provider account.", "error_code": "NOT_PROVIDER" }')
+ '<h2>Onboarding Steps</h2>'
+ '<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div><p>Providers must complete Steps 2-4 before they can go online and receive jobs.</p></div></div>'
+ ep("onboard-biz-get", "GET", "/api/v1/provider/onboarding/business", "Get current business details.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "business_name": "Haile Auto Repair", "tin_number": "TIN-001...", "service_categories": ["Towing Service", "General Repair"], "onboarding_step": 2 } }')
+ ep("onboard-biz", "PUT", "/api/v1/provider/onboarding/business", "Step 2: Set business details.", ["Authenticated"],
    headers=PROV_H,
    body={"business_name":"Haile Auto Repair","tin_number":"TIN-0012345678","service_categories":["Towing Service","Tire Change","General Repair"]},
    fields=[("business_name","string","Public-facing name",True),("tin_number","string","Tax ID",False),("service_categories","array","List of category names",True)],
    success='{ "status": "success", "message": "Business details saved.", "data": { "onboarding_step": 2 } }')
+ ep("onboard-loc-get", "GET", "/api/v1/provider/onboarding/location", "Get current location details.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "lat": 9.0192, "lng": 38.7525, "search_area": "Bole Sub-city", "specific_instructions": "Blue gate", "onboarding_step": 3 } }')
+ ep("onboard-loc", "PUT", "/api/v1/provider/onboarding/location", "Step 3: Set business location.", ["Authenticated"],
    headers=PROV_H,
    body={"lat":9.0192,"lng":38.7525,"search_area":"Bole Sub-city","specific_instructions":"Blue gate"},
    fields=[("lat","float","Latitude",True),("lng","float","Longitude",True),("search_area","string","Area description",False),("specific_instructions","string","Directions to find",False)],
    success='{ "status": "success", "message": "Location saved.", "data": { "onboarding_step": 3 } }')
+ ep("onboard-verify", "POST", "/api/v1/provider/onboarding/submit-verification", "Step 4: Submit verification documents (multipart/form-data supported).", ["Authenticated"],
    headers=PROV_MULTI_H,
    body={"business_license":"(binary document)","tin_certificate":"(binary document)","owner_id_front":"(binary document)"},
    fields=[("business_license","file","Business license doc",False),("tin_certificate","file","TIN certificate doc",False),("owner_id_front","file","Owner ID card doc",False)],
    success='{ "status": "success", "message": "Documents submitted for verification." }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER DASHBOARD + PROFILE
# ════════════════════════════════════════════════════════════════
write_page("provider-dashboard.html", page("Provider Dashboard & Profile", "endpoints/provider-dashboard.html", '''
<div class="page-header"><h1><i data-lucide="layout-dashboard" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Dashboard & Profile</h1>
<p class="subtitle">Business metrics and profile management.</p></div>
<h2>Dashboard</h2>
''' + ep("dashboard", "GET", "/api/v1/provider/dashboard/metrics", "Get dashboard metrics overview.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "today_jobs": 5, "total_revenue_today": 12500.00, "active_technicians": 3, "pending_requests": 2, "avg_rating": 4.7, "total_jobs_this_month": 45, "subscription_status": "ACTIVE", "subscription_days_remaining": 22 } }')
+ '<h2>Profile Settings</h2>'
+ ep("profile-settings-get", "GET", "/api/v1/provider/profile/settings", "Get current profile settings.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "public_phone": "+251922334455", "facebook_url": "...", "telegram_channel": "...", "address_instructions": "Blue gate", "gallery_urls": ["..."] } }')
+ ep("profile-settings", "PATCH", "/api/v1/provider/profile/settings", "Update public profile info. Supports multipart for gallery images.", ["Authenticated", "Provider"],
    headers=PROV_MULTI_H,
    body={"public_phone":"+251922334455","facebook_url":"https://facebook.com/haileauto","telegram_channel":"https://t.me/haileauto","address_instructions":"Blue gate near Bole Medhanialem","gallery_images":["(file1)","(file2)"]},
    fields=[("public_phone","string","Public phone number",False),("facebook_url","string","Facebook page",False),("telegram_channel","string","Telegram channel",False),("address_instructions","string","How to find",False),("gallery_images","file (multiple)","Array of images to upload",False)],
    success='{ "status": "success", "message": "Profile updated.", "data": { "public_phone": "+251922334455", "facebook_url": "...", "gallery_urls": ["..."] } }')
+ '<h2>Availability</h2>'
+ ep("availability-get", "GET", "/api/v1/provider/profile/availability", "Get current online/offline status.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "is_online": true } }')
+ ep("availability", "PATCH", "/api/v1/provider/profile/availability", "Toggle online/offline status.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"is_online":True},
    fields=[("is_online","boolean","true=online, false=offline",True)],
    success='{ "status": "success", "message": "You are now online." }',
    error='{ "status": "error", "message": "Subscription expired.", "error_code": "SUBSCRIPTION_EXPIRED" }')

+ '<h2>Notification Preferences</h2>'
+ ep("notif-prefs-get", "GET", "/api/v1/provider/profile/notification-preferences", "Get current push and email notification preferences.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "push_notifications": true, "email_notifications": false } }')
+ ep("notif-prefs-update", "PATCH", "/api/v1/provider/profile/notification-preferences", "Update push and/or email notification preferences.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"push_notifications":True,"email_notifications":True},
    fields=[("push_notifications","boolean","Enable/disable push notifications",False),("email_notifications","boolean","Enable/disable email notifications",False)],
    success='{ "status": "success", "message": "Notification preferences updated.", "data": { "push_notifications": true, "email_notifications": true } }')

+ '<h2>Change Password</h2>'
+ ep("change-password", "POST", "/api/v1/provider/profile/change-password", "Change the provider account password. Requires current password for verification.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"current_password":"OldPass123!","new_password":"NewSecure456!"},
    fields=[("current_password","string","Current account password",True),("new_password","string","New password (min 8 characters)",True)],
    success='{ "status": "success", "message": "Password changed successfully." }',
    error='{ "status": "error", "message": "Current password is incorrect.", "error_code": "INVALID_PASSWORD" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER SERVICES + TECHNICIANS
# ════════════════════════════════════════════════════════════════
write_page("provider-services.html", page("Services & Technicians", "endpoints/provider-services.html", '''
<div class="page-header"><h1><i data-lucide="wrench" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Service Catalog & Technicians</h1>
<p class="subtitle">Manage offered services and technician team.</p></div>
<h2>Service Catalog</h2>
''' + ep("pub-categories", "GET", "/api/v1/provider/services/categories", "List all active service categories.", ["Public"],
    success='{ "status": "success", "data": [{ "id": 1, "name": "Towing", "icon_url": "..." }] }')
+ ep("list-services", "GET", "/api/v1/provider/services/", "List provider's service offerings.", ["Authenticated", "Provider"], headers=PROV_H,
    success='{ "status": "success", "data": [{ "id": 1, "name": "AC Recharge", "base_price": 1500.00, "is_visible": true, "category": "General Repair" }] }')
+ ep("add-service", "POST", "/api/v1/provider/services/", "Add custom service with pricing.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"name":"AC Recharge","base_price":1500.00,"is_visible":True},
    fields=[("name","string","Service name",True),("base_price","decimal","Price in ETB",True),("is_visible","boolean","Show to drivers",False)],
    success='{ "status": "success", "data": { "id": 2, "name": "AC Recharge", "base_price": 1500.00, "is_visible": true } }')
+ ep("get-service", "GET", "/api/v1/provider/services/{id}", "Get service details.", ["Authenticated", "Provider"], headers=PROV_H,
    success='{ "status": "success", "data": { "id": 1, "name": "AC Recharge", "base_price": 1500.00, "is_visible": true, "category": "General Repair" } }')
+ ep("update-service", "PATCH", "/api/v1/provider/services/{id}", "Update service pricing or visibility.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"base_price":1800.00,"is_visible":True},
    fields=[("name","string","Service name",False),("base_price","decimal","Price in ETB",False),("is_visible","boolean","Show to drivers",False)],
    success='{ "status": "success", "data": { "id": 1, "name": "AC Recharge", "base_price": 1800.00, "is_visible": true } }')
+ ep("delete-service", "DELETE", "/api/v1/provider/services/{id}", "Remove a custom service from catalog.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "message": "Service deleted." }')
+ '<h2>Technician Management</h2>'
+ ep("list-techs", "GET", "/api/v1/provider/technicians/", "List all technicians.", ["Authenticated", "Provider"], headers=PROV_H,
    success='{ "status": "success", "data": [{ "id": 1, "full_name": "Dawit M.", "phone_number": "+251933445566", "specialties": ["towing"], "is_active": true }] }')
+ ep("add-tech", "POST", "/api/v1/provider/technicians/", "Add a new technician.", ["Authenticated", "Provider"],
    headers=PROV_MULTI_H,
    body={"full_name":"Dawit M.","phone_number":"+251933445566","specialties":["towing","electrician"],"photo":"(binary document)"},
    fields=[("full_name","string","Technician name",True),("phone_number","string","Phone",True),("specialties","array","Skill tags",False),("assigned_vehicle_plate","string","Vehicle plate",False),("photo","file","Profile photo",False)],
    success='{ "status": "success", "data": { "id": 2, "full_name": "Dawit M.", "phone_number": "+251933445566", "specialties": ["towing", "electrician"], "is_active": true } }')
+ ep("get-tech", "GET", "/api/v1/provider/technicians/{id}", "Get technician detail.", ["Authenticated", "Provider"], headers=PROV_H,
    success='{ "status": "success", "data": { "id": 1, "full_name": "Dawit M.", "phone_number": "+251933445566", "specialties": ["towing", "electrician"], "assigned_vehicle_plate": "AA-99999", "is_active": true, "photo_url": "https://..." } }')
+ ep("update-tech", "PUT", "/api/v1/provider/technicians/{id}", "Update technician info.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"full_name":"Dawit M.","specialties":["towing","electrician","tire_change"],"is_active":True},
    fields=[("full_name","string","Technician name",False),("specialties","array","Skill tags",False),("is_active","boolean","Active status",False),("assigned_vehicle_plate","string","Vehicle plate",False)],
    success='{ "status": "success", "data": { "id": 1, "full_name": "Dawit M.", "specialties": ["towing", "electrician", "tire_change"], "is_active": true } }')
+ ep("delete-tech", "DELETE", "/api/v1/provider/technicians/{id}", "Soft-delete technician.", ["Authenticated", "Provider"], headers=PROV_H,
    success='{ "status": "success", "message": "Technician deactivated." }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER INVENTORY
# ════════════════════════════════════════════════════════════════
write_page("provider-inventory.html", page("Inventory", "endpoints/provider-inventory.html", '''
<div class="page-header"><h1><i data-lucide="package" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Inventory Management</h1>
<p class="subtitle">Manage spare parts: add, update, search, and deduct stock.</p></div>
''' + ep("list-inv", "GET", "/api/v1/provider/inventory/", "List spare parts with optional search.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("search","string","Search by name/description",False),("category","string","Filter by category",False)],
    success='{ "status": "success", "data": [{ "id": 1, "name": "Brake Pad Set (Toyota)", "price": 2500.00, "quantity": 15, "low_stock_threshold": 3 }] }')
+ ep("add-part", "POST", "/api/v1/provider/inventory/", "Add new spare part.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"name":"Brake Pad Set (Toyota)","price":2500.00,"quantity":15,"low_stock_threshold":3,"description":"Front brake pads"},
    fields=[("name","string","Part name",True),("price","decimal","Price in ETB",True),("quantity","integer","Initial stock",True),("low_stock_threshold","integer","Low stock alert level",False),("description","string","Description",False)])
+ ep("get-part", "GET", "/api/v1/provider/inventory/{id}", "Get spare part detail.", ["Authenticated", "Provider"], headers=PROV_H,
    success='{ "status": "success", "data": { "id": 1, "name": "Brake Pad Set (Toyota)", "price": 2500.00, "quantity": 15, "low_stock_threshold": 3, "description": "Front brake pads" } }')
+ ep("update-part", "PUT", "/api/v1/provider/inventory/{id}", "Update spare part info.", ["Authenticated", "Provider"],
    headers=PROV_H, body={"name":"Brake Pad Set (Toyota)","price":2800.00,"quantity":20},
    fields=[("name","string","Part name",False),("price","decimal","Price in ETB",False),("quantity","integer","Stock count",False),("low_stock_threshold","integer","Low stock alert",False),("description","string","Description",False)],
    success='{ "status": "success", "data": { "id": 1, "name": "Brake Pad Set (Toyota)", "price": 2800.00, "quantity": 20 } }')
+ ep("delete-part", "DELETE", "/api/v1/provider/inventory/{id}", "Delete a spare part.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success" }')
+ ep("deduct-stock", "PATCH", "/api/v1/provider/inventory/{id}/deduct", "Deduct stock quantity.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"quantity":2},
    fields=[("quantity","integer","Amount to deduct (must be > 0)",True)],
    error='{ "status": "error", "message": "Insufficient stock.", "error_code": "INSUFFICIENT_STOCK" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER JOBS
# ════════════════════════════════════════════════════════════════
write_page("provider-jobs.html", page("Job Queue", "endpoints/provider-jobs.html", '''
<div class="page-header"><h1><i data-lucide="zap" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Job Queue Management</h1>
<p class="subtitle">Accept, reject, manage status, and finalize jobs.</p></div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Job = Service Request from provider perspective.</strong> State: PENDING → ACCEPTED → EN_ROUTE → ARRIVED → IN_PROGRESS → COMPLETED</p>
</div></div>
''' + ep("list-jobs", "GET", "/api/v1/provider/jobs/", "List all jobs with optional status filter.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("status","string","Filter: PENDING, ACCEPTED, etc.",False)],
    success='{ "status": "success", "data": [{ "id": 42, "status": "PENDING", "driver_name": "Abebe K.", "service_type": "Towing", "vehicle": "Toyota Corolla", "created_at": "2026-04-17T12:00:00Z" }] }')
+ ep("accept-job", "POST", "/api/v1/provider/jobs/{id}/accept", "Accept a pending job.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"technician_id":1,"eta_minutes":15},
    fields=[("technician_id","integer","Assigned technician ID",False),("eta_minutes","integer","Estimated arrival time",False)],
    success='{ "status": "success", "message": "Job accepted.", "data": { "status": "ACCEPTED" } }')
+ ep("reject-job", "POST", "/api/v1/provider/jobs/{id}/reject", "Reject a pending job.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"reason":"Fully booked today"},
    fields=[("reason","string","Rejection reason",False)],
    success='{ "status": "success", "message": "Job rejected.", "data": { "status": "REJECTED" } }')
+ ep("update-status", "PATCH", "/api/v1/provider/jobs/{id}/status", "Update job status through the state machine.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"status":"EN_ROUTE"},
    fields=[("status","string","New status: EN_ROUTE, ARRIVED, or IN_PROGRESS",True)],
    success='{ "status": "success", "message": "Status updated.", "data": { "id": 42, "status": "EN_ROUTE" } }',
    error='{ "status": "error", "message": "Invalid status transition.", "error_code": "BAD_REQUEST" }')
+ ep("finalize-job", "POST", "/api/v1/provider/jobs/{id}/finalize", "Complete and finalize a job with payment info.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"total_amount_collected":3500.00,"payment_method":"CASH","internal_notes":"Replaced front brake pads"},
    fields=[("total_amount_collected","decimal","Total charged in ETB",True),("payment_method","string","CASH, TELEBIRR, etc.",True),("internal_notes","string","Internal notes",False)],
    success='{ "status": "success", "message": "Job finalized.", "data": { "status": "COMPLETED", "total_collected": 3500.00 } }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER REVENUE + SUBSCRIPTIONS
# ════════════════════════════════════════════════════════════════
write_page("provider-revenue.html", page("Revenue, Subscriptions & Reviews", "endpoints/provider-revenue.html", '''
<div class="page-header"><h1><i data-lucide="banknote" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Revenue, Subscriptions & Reviews</h1>
<p class="subtitle">Revenue tracking, subscription management, and review handling.</p></div>
<h2>Revenue</h2>
''' + ep("rev-list", "GET", "/api/v1/provider/revenue/transactions", "List revenue transactions.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("date_from","date","Start date filter",False),("date_to","date","End date filter",False),("type","string","WALK_IN, JOB, or all",False)],
    success='{ "status": "success", "data": [{ "id": 1, "type": "JOB", "amount": 3500.00, "payment_method": "CASH", "service_provided": "Towing", "internal_notes": "...", "created_at": "2026-04-17T12:00:00Z" }] }')
+ ep("rev-walkin", "POST", "/api/v1/provider/revenue/walk-in", "Log manual walk-in revenue.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"amount":1200.00,"payment_method":"TELEBIRR","service_provided":"Oil change","technician_id":1,"internal_notes":"Regular customer"},
    fields=[("amount","decimal","Revenue amount in ETB",True),("payment_method","string","CASH, TELEBIRR, CHAPA, CBE, BANK_TRANSFER",False),("service_provided","string","Service description",False),("technician_id","integer","Assigned technician ID",False),("internal_notes","string","Private notes (not visible to driver)",False)])
+ ep("rev-export", "GET", "/api/v1/provider/revenue/export", "Download revenue as CSV.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("date_from","date","Start date",False),("date_to","date","End date",False)],
    success='Content-Type: text/csv — CSV file download')
+ '<h2>Subscriptions</h2>'
+ ep("sub-status", "GET", "/api/v1/provider/subscriptions/status", "Get current subscription status.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "status": "ACTIVE", "days_remaining": 22, "expires_on": "2026-04-10T..." } }')
+ ep("sub-proof", "POST", "/api/v1/provider/subscriptions/submit-proof", "Submit manual payment proof (multipart/form-data).", ["Authenticated"],
    headers=PROV_MULTI_H,
    body={"transaction_reference":"CBE-TXN-001","receipt_image":"(binary file)","payment_method":"CBE"},
    fields=[("transaction_reference","string","Bank transaction ref",True),("receipt_image","file","Receipt image file",False),("payment_method","string","Payment method used",False)],
    success='{ "status": "success", "message": "Payment proof submitted. Awaiting admin review." }')
+ ep("sub-pay", "POST", "/api/v1/provider/subscriptions/pay", "Initiate Chapa/Telebirr gateway payment.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "checkout_url": "https://checkout.chapa.co/...", "tx_ref": "RH-abc123" } }')
+ '<h2>Reviews</h2>'
+ ep("review-list", "GET", "/api/v1/provider/reviews/", "List reviews with stats.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "overall_rating": 4.7, "response_rate_percentage": 92.5, "total_reviews": 34, "reviews": [...] } }')
+ ep("review-reply", "POST", "/api/v1/provider/reviews/{id}/reply", "Reply to a review. Driver receives a push notification.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"reply_message":"Thank you!","mark_resolved":True},
    fields=[("reply_message","string","Reply text",True),("mark_resolved","boolean","Mark issue resolved",False)],
    success='{ "status": "success", "message": "Review reply saved." }',
    error='{ "status": "error", "message": "Already replied.", "error_code": "ALREADY_REPLIED" }')
+ ep("review-resolve", "PATCH", "/api/v1/provider/reviews/{id}/resolve", "Mark a negative review as resolved (shows 'issue resolved' badge to drivers).", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"resolution_note":"Issue was resolved with customer."},
    fields=[("resolution_note","string","Optional note about resolution",False)],
    success='{ "status": "success", "message": "Review marked as resolved." }',
    error='{ "status": "error", "message": "Review not found.", "error_code": "NOT_FOUND" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER MISC
# ════════════════════════════════════════════════════════════════
write_page("provider-misc.html", page("Messaging, Notifications & Utils", "endpoints/provider-misc.html", '''
<div class="page-header"><h1><i data-lucide="message-circle" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Messaging, Notifications & Utilities</h1>
<p class="subtitle">In-job chat, notification management, and file upload.</p></div>
<h2>In-Job Messaging</h2>
''' + ep("msg-list", "GET", "/api/v1/provider/jobs/{id}/messages", "Get chat history for a job.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "data": [{ "id": 1, "sender_name": "Dawit", "content": "On our way!", "created_at": "..." }] }')
+ ep("msg-send", "POST", "/api/v1/provider/jobs/{id}/messages", "Send a chat message.", ["Authenticated"],
    headers=PROV_H,
    body={"content":"We are on our way, ETA 10 minutes"},
    fields=[("content","string","Message text (non-empty)",True)],
    error='{ "status": "error", "message": "Chat only available during active jobs.", "error_code": "FORBIDDEN" }')
+ '<h2>Notifications</h2>'
+ ep("prov-notifs", "GET", "/api/v1/provider/notifications/", "List provider notifications.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "data": [{ "id": 1, "title": "New Job", "message": "...", "is_read": false, "created_at": "..." }] }')
+ ep("prov-notif-read", "PATCH", "/api/v1/provider/notifications/{id}/read", "Mark single notification as read.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "message": "Notification marked as read." }')
+ ep("prov-notif-read-all", "PATCH", "/api/v1/provider/notifications/read-all", "Mark all notifications as read.", ["Authenticated"],
    headers=PROV_H,
    success='{ "status": "success", "message": "5 notifications marked as read." }')
+ '<h2>Utilities</h2>'
+ ep("prov-upload", "POST", "/api/v1/provider/utils/upload-url", "Get presigned S3 upload URL.", ["Authenticated"],
    headers=PROV_H,
    body={"file_name":"business_license.pdf","content_type":"application/pdf"},
    fields=[("file_name","string","File name",True),("content_type","string","MIME type",False)])
+ ep("prov-upload-direct", "POST", "/api/v1/provider/utils/upload", "Upload a file directly (multipart/form-data). Max 10MB. Allowed: JPEG, PNG, WebP, GIF, PDF.", ["Authenticated"],
    headers=[("Authorization","Bearer {access_token}",True),("Content-Type","multipart/form-data",True)],
    body={"file":"(binary file data)"},
    fields=[("file","file","The file to upload (multipart field)",True)],
    success='{ "status": "success", "data": { "file_url": "https://roadhero-bucket.s3.eu-west-1.amazonaws.com/provider-uploads/abc123.pdf" } }',
    error='{ "status": "error", "message": "File too large. Maximum size is 10MB.", "error_code": "VALIDATION_ERROR" }'),
R), True)

print("  ✅ Provider endpoint pages complete")
print("\n✅ All endpoint documentation generated!")
