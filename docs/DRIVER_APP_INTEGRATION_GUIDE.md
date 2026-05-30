# Driver Mobile App — Integration Guide

> **Version:** 2.0 | **Last Updated:** May 2026 | **Platform:** Flutter (recommended)

---

## Table of Contents

1. [Platform Overview](#1-platform-overview)
2. [Architecture Understanding](#2-architecture-understanding)
3. [Authentication Flow](#3-authentication-flow)
4. [Profile & Settings](#4-profile--settings)
5. [Vehicle Management](#5-vehicle-management)
6. [Provider Discovery](#6-provider-discovery)
7. [Service Request Lifecycle](#7-service-request-lifecycle)
8. [Appointment Scheduling](#8-appointment-scheduling)
9. [Quote Workflow](#9-quote-workflow)
10. [Payment Flow](#10-payment-flow)
11. [Live Tracking](#11-live-tracking)
12. [Reviews & Ratings](#12-reviews--ratings)
13. [Favorites](#13-favorites)
14. [Notifications](#14-notifications)
15. [Support & Disputes](#15-support--disputes)
16. [File Uploads](#16-file-uploads)
17. [State Machine Reference](#17-state-machine-reference)
18. [Error Handling](#18-error-handling)
19. [Cross-Role Coordination](#19-cross-role-coordination)
20. [Frontend Architecture Recommendations](#20-frontend-architecture-recommendations)
21. [Common Mistakes](#21-common-mistakes)
22. [Implementation Roadmap](#22-implementation-roadmap)

---

## 1. Platform Overview

### What is RoadHero?

RoadHero is an **Ethiopian roadside assistance platform** connecting vehicle owners (Drivers) with service providers (Garages). Think of it as "Uber for car repairs" — a driver stranded with a flat tire, dead battery, or engine problem can instantly find and connect with nearby certified mechanics.

### How It Works (Big Picture)

```
DRIVER (Mobile App)          PROVIDER (Web App)          TECHNICIAN (Field App)
     │                            │                            │
     │  1. Request help           │                            │
     ├──────────────────────────▶ │  2. Sees incoming job      │
     │                            ├──────────────────────────▶ │  3. Gets assigned
     │  4. Sees ETA               │                            │
     │ ◀──────────────────────────┤  5. Sends quote            │
     │  6. Approves quote         │                            │
     ├──────────────────────────▶ │                            │
     │                            │                            │  7. Drives to location
     │  8. Live tracking          │                            │
     │ ◀──────────────────────────┤────────────────────────────┤  9. Updates status
     │                            │                            │  10. Fixes vehicle
     │  11. Pays                  │  12. Gets revenue          │
     │  13. Reviews               │                            │
```

### User Roles

| Role | App | Description |
|------|-----|-------------|
| **Driver** | Mobile (Flutter) | Vehicle owner requesting roadside help |
| **Service Provider** | Web (React) | Garage/business owner managing jobs, staff, inventory |
| **Technician** | Mobile/Web | Field mechanic assigned to jobs by their provider |
| **Admin** | Web | Platform operator managing approvals, reports |

### Key Business Concepts

- **Emergency Request** — Immediate help needed (e.g., flat tire on the road)
- **Scheduled Appointment** — Booked in advance for a specific date/time
- **Service Category** — Type of service (Towing, Battery, Oil Change, etc.)
- **Quote** — Itemized price breakdown created by provider during diagnosis
- **Broadcast** — System sends request to multiple nearby providers simultaneously
- **Escrow** — Digital payments are held until job is confirmed complete

---

## 2. Architecture Understanding

### API Base URLs

| Environment | URL |
|-------------|-----|
| Local | `http://localhost:8000` |
| Staging | `https://staging.roadhero.online` |
| Production | `https://roadhero.online` |

### All Driver Endpoints

All driver-facing APIs are under:
```
/api/v1/driver/
```

### Authentication

- **Type:** JWT (JSON Web Token)
- **Access Token:** Short-lived (~60 minutes), used in every request
- **Refresh Token:** Long-lived (~7 days), used to get new access tokens
- **Header:** `Authorization: Bearer <access_token>`

### Response Format

Every API returns this structure:

```json
{
  "success": true,
  "message": "Operation successful.",
  "data": { ... }
}
```

On error:
```json
{
  "success": false,
  "message": "Human-readable error message.",
  "error_code": "MACHINE_READABLE_CODE"
}
```

### Pagination

List endpoints return paginated results (default 20 per page):
```json
{
  "count": 45,
  "next": "http://api.example.com/resource/?page=2",
  "previous": null,
  "results": [...]
}
```

Some small lists (vehicles, favorites) are **not paginated** — they return the full array.

### File Uploads

Two methods:
1. **Presigned URL** — Get a URL, upload directly to S3 from the client
2. **Direct Upload** — Send file as `multipart/form-data` to backend

---

## 3. Authentication Flow

### Registration (3-Step)

```
Step 1: POST /auth/register    → Sends OTP to phone
Step 2: POST /auth/verify-otp  → Verifies OTP, creates account, returns JWT
Step 3: (Optional) Add vehicle during registration
```

#### Step 1: Register

```
POST /api/v1/driver/auth/register
```

**Request:**
```json
{
  "phone_number": "+251912345678",
  "full_name": "Abebe Kebede",
  "password": "SecurePass123!",
  "vehicle": {
    "make_id": 1,
    "model_id": 3,
    "plate_number": "AA-3-12345"
  }
}
```

**Response:**
```json
{
  "success": true,
  "message": "OTP sent successfully.",
  "data": {
    "debug_code": "123456"
  }
}
```

> **Frontend:** Show OTP input screen. In production, the `debug_code` field won't exist — OTP comes via SMS.

**Validations:**
- Phone must be valid Ethiopian format (`+251...`)
- Password minimum 8 characters
- Phone must be unique (error: `USER_EXISTS`)
- Vehicle data is optional but recommended

#### Step 2: Verify OTP

```
POST /api/v1/driver/auth/verify-otp
```

**Request:**
```json
{
  "phone_number": "+251912345678",
  "otp": "123456"
}
```

**Response (Success — 201):**
```json
{
  "success": true,
  "data": {
    "token": "eyJ...",
    "refresh": "eyJ...",
    "user": {
      "id": 5,
      "phone_number": "+251912345678",
      "full_name": "Abebe Kebede",
      "role": "DRIVER",
      "is_verified": true
    }
  }
}
```

> **Frontend:** Store `token` and `refresh` securely (Flutter Secure Storage). Navigate to home screen.

**Error codes:**
- `INVALID_OTP` — Wrong code
- `OTP_EXPIRED` — Expired (5 min lifetime)
- `REGISTRATION_EXPIRED` — Registration data lost, restart

### Login

```
POST /api/v1/driver/auth/login
```

**Request:**
```json
{
  "phone_number": "+251912345678",
  "password": "SecurePass123!",
  "device_token": "firebase_fcm_token"
}
```

> **Important:** Always send `device_token` on login to enable push notifications.

**Response:**
```json
{
  "success": true,
  "data": {
    "token": "eyJ...",
    "refresh": "eyJ...",
    "user": { ... }
  }
}
```

**Error codes:**
- `UNAUTHORIZED` — Wrong credentials
- `UNVERIFIED_ACCOUNT` — Phone not verified

### Token Refresh

When access token expires (HTTP 401), refresh it:

```
POST /api/v1/driver/auth/token/refresh/
```

**Request:**
```json
{
  "refresh": "eyJ..."
}
```

**Response:**
```json
{
  "access": "new_eyJ..."
}
```

> **Frontend:** Implement an HTTP interceptor that catches 401s, calls refresh, retries the original request. If refresh also fails → force logout.

### Logout

```
POST /api/v1/driver/auth/logout
Headers: Authorization: Bearer <token>
```

**Request:**
```json
{
  "refresh": "stored_refresh_token"
}
```

> Blacklists the refresh token and clears the FCM device token on the server.

### Password Reset

```
Step 1: POST /auth/forgot-password  → { "phone_number": "..." }
Step 2: POST /auth/reset-password   → { "phone_number", "otp", "new_password" }
```

---

## 4. Profile & Settings

### Get Profile

```
GET /api/v1/driver/users/me
Headers: Authorization: Bearer <token>
```

**Response includes:** id, phone_number, full_name, email, profile_picture_url, role, language, is_verified, push_notifications, vehicles[]

### Update Profile

```
PUT /api/v1/driver/users/me
```

**Body:**
```json
{
  "full_name": "Abebe K.",
  "email": "abebe@email.com",
  "profile_picture_url": "https://..."
}
```

> `phone_number` and `role` are read-only.

### Settings

```
GET  /api/v1/driver/users/me/settings
PATCH /api/v1/driver/users/me/settings
```

**Settable fields:**
- `language`: `"EN"` or `"AM"` (Amharic)
- `push_notifications`: `true` / `false`

---

## 5. Vehicle Management

A driver can have multiple vehicles. One must be selected when creating a service request.

### List Vehicles

```
GET /api/v1/driver/vehicles/
```

Returns full array (no pagination).

### Add Vehicle

```
POST /api/v1/driver/vehicles/
```

**Body:**
```json
{
  "make_id": 1,
  "model_id": 3,
  "year": 2020,
  "plate_number": "AA-3-67890"
}
```

> Use `/meta/vehicle-makes` and `/meta/vehicle-makes/{id}/models` to populate dropdowns.

### Update Vehicle

```
PUT /api/v1/driver/vehicles/{id}
```

### Delete Vehicle

```
DELETE /api/v1/driver/vehicles/{id}
```

---

## 6. Provider Discovery

### Find Nearby Providers

```
GET /api/v1/driver/providers/nearby?lat=9.0192&lng=38.7525&radius_km=10
```

**All Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `lat` | float | Yes | Latitude |
| `lng` | float | Yes | Longitude |
| `radius_km` | float | No | Search radius (omit for all) |
| `is_online` | bool | No | Filter online-only providers |
| `service_type_id` | int | No | Filter by service category |
| `min_rating` | float | No | Minimum star rating |
| `is_verified` | bool | No | Only admin-verified providers |
| `search` | string | No | Search by name |
| `sort_by` | string | No | `distance` (default), `rating`, `name` |
| `limit` | int | No | Max results (default: all) |

**Response item:**
```json
{
  "id": 2,
  "business_name": "Kassa Auto Garage",
  "distance_km": 2.4,
  "rating": 4.7,
  "rating_count": 53,
  "is_online": true,
  "is_verified": true,
  "services": ["Towing", "Engine Repair", "Battery"],
  "location": { "lat": 9.02, "lng": 38.75, "address": "Bole Road" }
}
```

> **Frontend:** Show on map + list view. Use `distance_km` for display. Coordinates must be within Ethiopia bounds.

### Provider Detail

```
GET /api/v1/driver/providers/{id}
```

Returns full profile: services, ratings, operating hours, photos, spare parts availability.

### Provider Spare Parts

```
GET /api/v1/driver/providers/{id}/spare-parts?search=brake
```

Shows what parts a provider has in stock (for price transparency).

---

## 7. Service Request Lifecycle

This is the **core of the app**. A ServiceRequest represents one complete assistance interaction.

### Status Flow (State Machine)

```
PENDING → ACCEPTED → EN_ROUTE → ARRIVED → DIAGNOSING → QUOTE_PENDING
    ↓                                                        ↓
CANCELLED                                              QUOTE_ACCEPTED → IN_PROGRESS → COMPLETED
    ↓                                                        ↓
REJECTED                                               CANCELLED (by driver)
```

**Terminal states:** COMPLETED, CANCELLED, REJECTED

### Creating a Request

```
POST /api/v1/driver/requests/
Headers: Authorization: Bearer <token>
```

**Emergency Request:**
```json
{
  "service_type_id": 1,
  "vehicle_id": 5,
  "description": "Engine overheating on Bole Road",
  "location": {
    "lat": 9.0054,
    "lng": 38.7636,
    "address": "Bole Road near Edna Mall, Addis Ababa"
  },
  "is_scheduled": false,
  "provider_id": 2
}
```

**Fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `service_type_id` | Yes | From `/meta/service-types` |
| `vehicle_id` | Yes | Must belong to driver |
| `description` | Yes | Problem description |
| `location.lat` | Yes | GPS latitude |
| `location.lng` | Yes | GPS longitude |
| `location.address` | No | Reverse-geocoded address |
| `is_scheduled` | No | Default false (emergency) |
| `scheduled_time` | If scheduled | ISO 8601 datetime, min 2hrs ahead |
| `provider_id` | No | Direct to specific provider, or omit for broadcast |
| `photo_url` | No | URL of uploaded damage photo |

**Business Rules:**
- Driver cannot have 2 active requests simultaneously
- Vehicle must belong to the authenticated driver
- If `provider_id` specified: checks provider is online, verified, and available
- If `is_scheduled`: validates against provider's availability slots and daily capacity
- If no `provider_id`: request enters **broadcast** — system notifies all nearby providers

**Response:**
```json
{
  "success": true,
  "data": {
    "request_id": 42,
    "status": "PENDING",
    "is_scheduled": false,
    "broadcast_radius_km": 10.0,
    "broadcast_expires_at": "2026-05-15T12:10:00Z"
  }
}
```

### Listing Requests

```
GET /api/v1/driver/requests/?status_group=active
GET /api/v1/driver/requests/?status_group=scheduled
GET /api/v1/driver/requests/?status_group=history
```

| status_group | Shows |
|--------------|-------|
| `active` | PENDING, ACCEPTED, EN_ROUTE, ARRIVED, DIAGNOSING, QUOTE_PENDING, QUOTE_ACCEPTED, IN_PROGRESS |
| `scheduled` | Active requests with `is_scheduled=true`, sorted by scheduled_time |
| `history` | COMPLETED, CANCELLED, REJECTED |

### Request Detail

```
GET /api/v1/driver/requests/{id}
```

Returns full request with provider info, technician, quote, ETA, timestamps.

### Cancel Request

```
PATCH /api/v1/driver/requests/{id}/cancel
```

```json
{
  "reason": "Found another provider closer"
}
```

**Allowed from:** PENDING, ACCEPTED only. Cannot cancel once work has started.

### Rebook

```
POST /api/v1/driver/requests/{id}/rebook
```

Creates a new request from a cancelled/rejected one, copying the original details back to the broadcast pool.

---

## 8. Appointment Scheduling

### How Scheduling Works

1. Driver selects `is_scheduled: true` + `scheduled_time`
2. System validates:
   - Time is ≥ 2 hours from now
   - Provider has an availability slot on that day/time
   - Provider is not on an unavailability date
   - Provider hasn't exceeded `max_concurrent_jobs` for that slot
3. Request is created with status PENDING
4. Provider sees it in their scheduled queue
5. Provider accepts → appointment confirmed

### Reschedule

```
PATCH /api/v1/driver/requests/{id}/reschedule
```

```json
{
  "scheduled_time": "2026-06-05T14:00:00+03:00"
}
```

**Rules:**
- Only scheduled requests (is_scheduled=true)
- Only PENDING or ACCEPTED status
- New time must be ≥ 2 hours ahead
- Re-validates provider availability
- Notifies provider of the change

---

## 9. Quote Workflow

### What is a Quote?

When a technician diagnoses a vehicle, they create an **itemized quote** listing:
- Parts needed (with prices)
- Labor charges
- Additional fees
- Optional discounts

The driver then approves or rejects the quote before work begins.

### Quote Lifecycle (from Driver's perspective)

```
Provider creates quote (DRAFT)
    ↓
Provider submits quote (SENT)
    ↓
Driver receives notification "New quote for your request"
    ↓
Driver views quote detail
    ↓
├── Approve → APPROVED → Work begins
└── Reject (with optional counter-offer) → REJECTED
         ↓
    Provider may revise → REVISED → Sent again
```

### Viewing a Quote

The quote appears in the request detail response once it's submitted:
```json
{
  "request_id": 42,
  "status": "QUOTE_PENDING",
  "quote": {
    "id": 7,
    "status": "SENT",
    "total_amount": 2850.00,
    "total_labor": 1000.00,
    "total_parts": 1850.00,
    "transparency_score": 70,
    "items": [
      { "description": "Alternator Belt", "type": "PART", "qty": 1, "unit_price": 850.00, "total": 850.00 },
      { "description": "Alternator Unit", "type": "PART", "qty": 1, "unit_price": 1000.00, "total": 1000.00 },
      { "description": "Replacement Labor", "type": "LABOR", "qty": 2, "unit_price": 500.00, "total": 1000.00 }
    ],
    "notes": "Belt and alternator both need replacement.",
    "expires_at": "2026-05-16T18:00:00Z"
  }
}
```

### Approve Quote

> **CRITICAL RULE:** You can ONLY approve a Quote that is in `"status": "SENT"`. If the Quote is in `"status": "DRAFT"`, the API will return a 404 `NOT_FOUND` error. The Provider must click "Submit" on their end first.

```
POST /api/v1/provider/quotes/{quote_id}/approve
Headers: Authorization: Bearer <driver_access_token>
```

> Note: This endpoint is under `/provider/quotes/` but uses the **driver's token**. The backend checks ownership.

### Reject Quote

```
POST /api/v1/provider/quotes/{quote_id}/reject
Headers: Authorization: Bearer <driver_access_token>
```

```json
{
  "reason": "Price too high for this service",
  "counter_offer": 2000.00
}
```

The `counter_offer` is optional — if provided, the provider sees it as a suggested amount.

---

## 10. Payment Flow

Payment happens after quote approval (digital) or job finalization (cash).

### Chapa Payment (Digital)

```
POST /api/v1/driver/requests/{id}/pay/chapa
```

**Response:**
```json
{
  "success": true,
  "data": {
    "checkout_url": "https://checkout.chapa.co/...",
    "tx_ref": "RH-JOB-42-abc123"
  }
}
```

> **Frontend Implementation Flow for Chapa:**
> 1. Call this endpoint to get the `checkout_url`.
> 2. Open `checkout_url` in an in-app browser (WebView or URL launcher).
> 3. The driver completes the payment directly on Chapa's platform (card/telebirr/bank).
> 4. **Important (Webhooks):** You do NOT need to manually verify the payment. Upon successful payment, Chapa sends an automatic server-to-server webhook (`POST /api/v1/webhooks/chapa`) to RoadHero's backend.
> 5. The backend validates the webhook hash and automatically updates the job status to `COMPLETED` and the payment status to `COMPLETED`.
> 6. Your app should listen for the `PAYMENT` push notification which will be sent when the webhook processes, serving as the signal to update your UI.

### Cash/Manual Payment

```
POST /api/v1/driver/requests/{id}/pay/manual
```

```json
{
  "amount": 2850.00,
  "method": "CASH"
}
```

> Used when driver pays cash directly to the technician.

### Payment Status Flow

```
PENDING → HOLD (escrow) → RELEASED (to provider) → COMPLETED
                ↓
            REFUNDED (if disputed/cancelled)
```

### How is the Final Payment Amount Calculated?
Unlike purely distance-based apps, **RoadHero does not Auto-Generate a fixed price**. The final checkout amount you pay is driven purely by the **Itemized Quote** that the provider submitted.
- The `total_amount` is calculated by the Backend Engine automatically summing up all `PART`, `LABOR`, and `FEE` line items, minus any `DISCOUNT` items.
- If there is no quote attached to the job (e.g. it was just a quick inspection), the checkout defaults to the Provider's standard flat inspection fee.

---

## 11. Live Tracking

### Get Tracking Info

```
GET /api/v1/driver/requests/{id}/tracking
```

**Response:**
```json
{
  "status": "EN_ROUTE",
  "provider_location": { "lat": 9.01, "lng": 38.76 },
  "eta_minutes": 12,
  "technician_name": "Dawit Haile",
  "technician_phone": "+251922334455",
  "updated_at": "2026-05-15T11:00:00Z"
}
```

> **Frontend:** Poll this endpoint every 10-15 seconds while status is EN_ROUTE or ARRIVED. Show provider's pin on map with ETA.

### When to Poll

| Request Status | Poll? | Frequency |
|----------------|-------|-----------|
| PENDING | No | Wait for push notification |
| ACCEPTED | Poll | Every 30s (waiting for dispatch) |
| EN_ROUTE | Poll | Every 10-15s (show map) |
| ARRIVED | Stop | Technician is on site |
| IN_PROGRESS | No | Wait for completion |

---

## 12. Reviews & Ratings

After a job is COMPLETED:

```
POST /api/v1/driver/requests/{id}/reviews
```

```json
{
  "rating": 5,
  "comment": "Excellent service, arrived quickly!",
  "tags": ["Fast Service", "Professional", "Fair Price"]
}
```

**Rules:**
- Only for COMPLETED requests
- Rating: 1-5 (integer)
- One review per request
- Cannot modify after submission

---

## 13. Favorites

### List

```
GET /api/v1/driver/favorites/
```

### Add

```
POST /api/v1/driver/favorites/
Body: { "provider_id": 2 }
```

### Remove

```
DELETE /api/v1/driver/favorites/{provider_id}
```

---

## 14. Notifications

### List

```
GET /api/v1/driver/notifications/
```

Returns paginated notifications with:
- `title`, `message`, `notification_type`
- `is_read`, `created_at`
- `related_object_id`, `related_object_type` (for deep-linking)

### Mark Read

```
PATCH /api/v1/driver/notifications/{id}/read
PATCH /api/v1/driver/notifications/read-all
```

### Push Notification Types

| Type | When | Frontend Action |
|------|------|-----------------|
| `REQUEST` | Provider accepts/rejects request | Navigate to request detail |
| `QUOTE` | New quote submitted | Show quote review screen |
| `REMINDER` | Appointment in 2 hours | Show upcoming appointment |
| `SYSTEM` | Platform announcements | Show notification center |
| `PAYMENT` | Payment confirmed/refunded | Show payment status |

> **Frontend:** Register FCM token on login. Handle push notifications with deep-linking to the relevant screen.

---

## 15. Support & Disputes

### Create Thread

```
POST /api/v1/driver/support/threads
```

```json
{
  "subject": "Provider did not show up",
  "thread_type": "DISPUTE",
  "related_request_id": 42,
  "initial_message": "I waited 45 minutes but no one came."
}
```

### List Threads

```
GET /api/v1/driver/support/threads
```

### Thread Messages

```
GET  /api/v1/driver/support/threads/{id}/messages
POST /api/v1/driver/support/threads/{id}/messages
Body: { "content": "Any update?" }
```

---

## 16. File Uploads

### Presigned URL (Recommended)

```
POST /api/v1/driver/utils/upload-url
Body: { "file_name": "damage.jpg", "content_type": "image/jpeg" }
```

**Response:**
```json
{
  "upload_url": "https://s3.amazonaws.com/...",
  "file_url": "https://roadhero-bucket.s3.amazonaws.com/uploads/abc.jpg"
}
```

**Flow:**
1. Get presigned URL from backend
2. PUT file directly to S3 using the `upload_url`
3. Use `file_url` in subsequent API calls (profile picture, request photo, etc.)

### Direct Upload

```
POST /api/v1/driver/utils/upload
Content-Type: multipart/form-data
Body: file=<binary>
```

---

## 17. State Machine Reference

### ServiceRequest Status Transitions

| From | To | Who Triggers | What Happens |
|------|-----|--------------|--------------|
| PENDING | ACCEPTED | Provider | Provider accepts job, ETA set |
| PENDING | REJECTED | Provider | No one available |
| PENDING | CANCELLED | Driver | Driver cancels |
| ACCEPTED | EN_ROUTE | Provider/Tech | Technician dispatched |
| EN_ROUTE | ARRIVED | Technician | On-site |
| ARRIVED | DIAGNOSING | Technician | Inspection started |
| DIAGNOSING | QUOTE_PENDING | Provider | Quote submitted |
| QUOTE_PENDING | QUOTE_ACCEPTED | Driver | Driver approves quote |
| QUOTE_PENDING | CANCELLED | Driver | Driver rejects, cancels |
| QUOTE_ACCEPTED | IN_PROGRESS | Technician | Work begins |
| IN_PROGRESS | COMPLETED | Provider | Job finalized |

### What Driver Should Show Per Status

| Status | UI Screen |
|--------|-----------|
| PENDING | "Searching for provider..." with countdown |
| ACCEPTED | "Provider accepted! ETA: X min" |
| EN_ROUTE | Map with live provider location |
| ARRIVED | "Technician has arrived" |
| DIAGNOSING | "Inspecting your vehicle..." |
| QUOTE_PENDING | **Quote review screen** (approve/reject) |
| QUOTE_ACCEPTED | "Work authorized. Awaiting start." |
| IN_PROGRESS | "Work in progress..." |
| COMPLETED | "Job complete! Rate your experience." |
| CANCELLED | "Request cancelled." |

---

## 18. Error Handling

### HTTP Status Codes

| Code | Meaning | Action |
|------|---------|--------|
| 200 | Success | Process response |
| 201 | Created | Process response |
| 400 | Bad Request | Show validation error to user |
| 401 | Unauthorized | Refresh token, retry. If fails → logout |
| 403 | Forbidden | User lacks permission |
| 404 | Not Found | Show "not found" state |
| 409 | Conflict | Resource already exists |
| 429 | Rate Limited | Wait and retry after delay |
| 500 | Server Error | Show generic error, allow retry |

### Error Code Handling

```dart
// Pseudo-code for error handling
switch (response.error_code) {
  case "UNAUTHORIZED": refreshToken(); break;
  case "USER_EXISTS": showError("Account already exists"); break;
  case "INVALID_OTP": showError("Wrong code, try again"); break;
  case "VALIDATION_ERROR": showFieldErrors(response.message); break;
  case "ACTIVE_REQUEST_EXISTS": navigateToActiveRequest(); break;
  case "PROVIDER_UNAVAILABLE": showError("Provider not available at this time"); break;
}
```

### Token Refresh Interceptor

```dart
// Dart/Dio interceptor pseudo-code
onError(error) {
  if (error.statusCode == 401 && !isRefreshing) {
    isRefreshing = true;
    newToken = await refreshToken();
    if (newToken != null) {
      retryRequest(error.request, newToken);
    } else {
      forceLogout();
    }
  }
}
```

---

## 19. Cross-Role Coordination

### Emergency Request Flow (All Roles)

```
Timeline:
─────────────────────────────────────────────────────────────────

Driver App                Provider Web App          Technician App
─────────────────────────────────────────────────────────────────
Creates request    →
                          Push: "New job nearby"
                          Sees in pending queue
                          Accepts + assigns tech   →
                                                    Push: "New job assigned"
← Push: "Accepted!                                  
   ETA: 15 min"                                     Updates → EN_ROUTE
← Tracking updates                                  Driving to location
                                                    Updates → ARRIVED
← "Tech has arrived"                                Inspects vehicle
                          Creates quote
← Push: "Quote ready"                              
Reviews quote
Approves                  
                          Sees approval             Updates → IN_PROGRESS
                                                    Performs repair
                          Finalizes job             Updates → COMPLETED
← "Job complete!"
Pays (Chapa/Cash)
Leaves review        →    Sees review
─────────────────────────────────────────────────────────────────
```

### What the Driver Should Do at Each Step

1. **After creating request:** Show "Searching..." screen. Poll or wait for push.
2. **After ACCEPTED push:** Show provider card with ETA. Start polling tracking.
3. **After EN_ROUTE:** Show map with live technician location.
4. **After ARRIVED:** Stop polling. Show "On site" indicator.
5. **After QUOTE_PENDING push:** Navigate to quote review screen.
6. **After approving quote:** Show "Work authorized" screen.
7. **After COMPLETED push:** Show completion screen with payment + review CTAs.

---

## 20. Frontend Architecture Recommendations

### Recommended Stack (Flutter)

```
lib/
├── core/
│   ├── api/
│   │   ├── api_client.dart          // Dio client with interceptors
│   │   ├── token_manager.dart       // Secure storage + refresh
│   │   └── endpoints.dart           // URL constants
│   ├── models/                      // Data models
│   └── utils/
├── features/
│   ├── auth/
│   ├── home/
│   ├── vehicles/
│   ├── providers/
│   ├── requests/
│   ├── notifications/
│   └── support/
├── shared/
│   ├── widgets/
│   └── state/                       // Riverpod/BLoC providers
```

### Key Principles

1. **Token Interceptor** — Auto-refresh on 401, queue concurrent requests
2. **Polling Manager** — Start/stop tracking polls based on request status
3. **Push Handler** — Deep-link to correct screen based on notification type
4. **Optimistic UI** — Show cancel/approve immediately, revert on error
5. **Cache** — Cache provider list, vehicle makes (they rarely change)
6. **Offline Indicator** — Show banner when no connectivity

### State Management

- **Active request** — Single source of truth, poll/push updated
- **Vehicles** — Fetched once, invalidated on add/delete
- **Notifications** — Paginated list + unread counter
- **Provider search** — Fresh on every search (location-dependent)

---

## 21. Common Mistakes

| Mistake | Correct Approach |
|---------|-----------------|
| Not sending `device_token` on login | Always pass FCM token to enable push |
| Hardcoding provider_id for testing | Use provider discovery flow |
| Not checking active request limit | Show "you have an active request" state |
| Polling after ARRIVED status | Stop polling, save battery |
| Ignoring `scheduled_time` validation | Show error if < 2 hours ahead |
| Not handling quote expiry | Check `expires_at`, show countdown |
| Sending wrong token for quote approve | Use driver's token, not provider's |
| Not refreshing after token expiry | Implement automatic refresh interceptor |
| Uploading files without presigned URL | Always get presigned URL first |
| Not deep-linking from notifications | Map notification type → screen |

---

## 22. Implementation Roadmap

### Phase 1: Foundation
1. Authentication (register, OTP, login, token refresh, logout)
2. Profile screen (view/edit)
3. Settings screen (language, notifications)

### Phase 2: Vehicle & Discovery
4. Vehicle management (CRUD)
5. Meta data endpoints (makes, models, service types)
6. Provider discovery (map + list view)
7. Provider detail page

### Phase 3: Core Flow
8. Create service request (emergency)
9. Request list (active/history)
10. Request detail screen
11. Cancel request

### Phase 4: Real-Time
12. Push notification integration (FCM)
13. Live tracking (polling)
14. Notification list/mark-read

### Phase 5: Quote & Payment
15. Quote review screen
16. Quote approve/reject
17. Chapa payment integration (WebView)
18. Cash payment confirmation

### Phase 6: Scheduling
19. Scheduled appointment creation
20. Reschedule flow
21. Appointment list

### Phase 7: Engagement
22. Reviews
23. Favorites
24. Support threads
25. File uploads

---

*End of Driver App Integration Guide*
