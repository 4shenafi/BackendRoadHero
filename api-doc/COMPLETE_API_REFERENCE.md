# RoadHero API — Complete Reference (v2.0)

> **Base URL:** `https://roadhero.online/api/v1`
> **Auth:** JWT Bearer tokens via `Authorization: Bearer {token}`
> **Content-Type:** `application/json` (unless noted as `multipart/form-data`)
> **Response Envelope:** All responses follow `{ "status": "success"|"error", "message": "...", "data": {...} }`

---

## Table of Contents

1. [Authentication](#1-authentication)
2. [Driver App](#2-driver-app)
3. [Provider App](#3-provider-app)
4. [V2 — Technician Sub-Accounts](#4-v2--technician-sub-accounts)
5. [V2 — Quote Engine](#5-v2--quote-engine)
6. [V2 — Technician App Endpoints](#6-v2--technician-app-endpoints)
7. [V2 — Analytics Dashboard](#7-v2--analytics-dashboard)
8. [Legacy / Shared Endpoints](#8-legacy--shared-endpoints)
9. [Admin Analytics](#9-admin-analytics)
10. [Webhooks](#10-webhooks)
11. [State Machine Reference](#11-state-machine-reference)
12. [Error Codes](#12-error-codes)
13. [Pagination & Filtering](#13-pagination--filtering)
14. [Changelog vs Previous Version](#14-changelog-vs-previous-version)

---

## 1. Authentication

All protected endpoints require:
```
Authorization: Bearer {access_token}
```

Access tokens expire in 15 minutes. Use the refresh endpoint to get a new one.

### JWT Token Lifecycle
| Token | Lifetime | Scope |
|-------|----------|-------|
| `access` | 15 min | API calls |
| `refresh` | 7 days | Token renewal |

---

## 2. Driver App

### 2.1 Meta / Reference Data (Public)

| # | Method | Endpoint | Description |
|---|--------|----------|-------------|
| 1 | `GET` | `/driver/meta/vehicle-makes` | List all vehicle makes |
| 2 | `GET` | `/driver/meta/vehicle-makes/{make_id}/models` | List models for a make |
| 3 | `GET` | `/driver/meta/service-types` | List all service types |

**No authentication required.**

#### Example: List Vehicle Makes
```bash
curl https://roadhero.online/api/v1/driver/meta/vehicle-makes
```
```json
{ "status": "success", "data": [{ "id": 1, "name": "Toyota" }, { "id": 2, "name": "Nissan" }] }
```

---

### 2.2 Driver Authentication

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 4 | `POST` | `/driver/auth/register` | Register new driver | None |
| 5 | `POST` | `/driver/auth/verify-otp` | Verify OTP code | None |
| 6 | `POST` | `/driver/auth/login` | Login with phone + password | None |
| 7 | `POST` | `/driver/auth/logout` | Blacklist refresh token | Bearer |
| 8 | `POST` | `/driver/auth/token/refresh/` | Refresh access token | None |
| 9 | `POST` | `/driver/auth/forgot-password` | Request password reset OTP | None |
| 10 | `POST` | `/driver/auth/reset-password` | Reset password with OTP | None |

#### `POST /driver/auth/register`
```json
// Request
{ "phone_number": "+251911223344", "full_name": "Abebe Kebede", "password": "securePass123" }

// Success (201)
{ "status": "success", "message": "OTP sent.", "data": { "user_id": 1 } }

// Error (400)
{ "status": "error", "message": "Phone number already registered.", "error_code": "PHONE_EXISTS" }
```

#### `POST /driver/auth/verify-otp`
```json
// Request
{ "phone_number": "+251911223344", "otp": "123456" }

// Success (200)
{ "status": "success", "data": { "access": "eyJ...", "refresh": "eyJ..." } }
```

#### `POST /driver/auth/login`
```json
// Request
{ "phone_number": "+251911223344", "password": "securePass123" }

// Success (200)
{ "status": "success", "data": { "access": "eyJ...", "refresh": "eyJ..." } }

// Error (401)
{ "status": "error", "message": "Invalid credentials." }
```

#### `POST /driver/auth/token/refresh/`
```json
// Request
{ "refresh": "eyJ_refresh_token..." }

// Success (200)
{ "status": "success", "data": { "access": "eyJ_new_access..." } }
```

#### `POST /driver/auth/forgot-password`
```json
// Request
{ "phone_number": "+251911223344" }
// Success (200)
{ "status": "success", "message": "Reset OTP sent." }
```

#### `POST /driver/auth/reset-password`
```json
// Request
{ "phone_number": "+251911223344", "otp": "123456", "new_password": "newSecure456" }
// Success (200)
{ "status": "success", "message": "Password reset successfully." }
```

---

### 2.3 Driver Profile & Settings

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 11 | `GET/PATCH` | `/driver/users/me` | Get or update profile | Bearer |
| 12 | `GET/PATCH` | `/driver/users/me/settings` | Get or update settings | Bearer |

#### `GET /driver/users/me`
```json
// Response (200)
{
  "status": "success",
  "data": {
    "id": 1, "full_name": "Abebe K.", "phone_number": "+251911223344",
    "email": "abebe@example.com", "profile_picture_url": "https://...",
    "language": "AM", "created_at": "2026-01-15T10:00:00Z"
  }
}
```

#### `PATCH /driver/users/me`
```json
// Request
{ "full_name": "Abebe Kebede", "email": "abebe@new.com" }
// Response (200)
{ "status": "success", "data": { ... } }
```

#### `GET /driver/users/me/settings`
```json
{ "status": "success", "data": { "language": "EN", "push_notifications": true } }
```

#### `PATCH /driver/users/me/settings`
```json
// Request
{ "language": "AM", "push_notifications": false }
```

---

### 2.4 Vehicle Management

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 13 | `GET/POST` | `/driver/vehicles/` | List / Add vehicles | Bearer |
| 14 | `GET/PUT/DELETE` | `/driver/vehicles/{id}` | Get / Update / Delete vehicle | Bearer |

#### `POST /driver/vehicles/`
```json
// Request
{ "make_id": 1, "model_id": 3, "year": 2020, "plate_number": "AA-67890" }

// Response (201)
{ "status": "success", "data": { "id": 5, "make": "Toyota", "model": "Corolla", "year": 2020, "plate_number": "AA-67890" } }
```

---

### 2.5 Provider Discovery

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 15 | `GET` | `/driver/providers/nearby` | Find nearby providers | Bearer |
| 16 | `GET` | `/driver/providers/{id}` | Provider detail | Bearer |
| 17 | `GET` | `/driver/providers/{id}/spare-parts` | Provider's spare parts list | Bearer |

#### `GET /driver/providers/nearby`
**Query Params:** `lat` (float, required), `lng` (float, required), `radius_km` (float, optional, default=5), `service_type` (string, optional)
```json
// Response (200)
{
  "status": "success",
  "data": {
    "count": 2,
    "results": [
      { "provider_id": 5, "business_name": "Haile Auto", "rating": 4.8, "distance_km": 1.2, "is_online": true, "services": [...] }
    ]
  }
}
```

---

### 2.6 Service Requests

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 18 | `GET/POST` | `/driver/requests/` | List / Create request | Bearer |
| 19 | `GET` | `/driver/requests/{id}` | Request detail | Bearer |
| 20 | `GET` | `/driver/requests/{id}/tracking` | Live tracking data | Bearer |
| 21 | `POST` | `/driver/requests/{id}/cancel` | Cancel request | Bearer |
| 22 | `POST` | `/driver/requests/{id}/rebook` | Rebook a cancelled/completed request | Bearer |
| 23 | `POST` | `/driver/requests/{id}/reviews` | Submit review | Bearer |
| 24 | `POST` | `/driver/requests/{id}/pay/chapa` | Initiate Chapa payment | Bearer |
| 25 | `POST` | `/driver/requests/{id}/pay/manual` | Confirm manual/cash payment | Bearer |

#### `POST /driver/requests/` — Create Service Request
```json
// Request
{
  "service_type_id": 3,
  "vehicle_id": 5,
  "incident_location": { "lat": 9.0192, "lng": 38.7525 },
  "description": "Car won't start",
  "provider_id": 10,         // Optional: direct request
  "scheduled_time": null      // null = roadside emergency, ISO string = appointment
}

// Response (201)
{
  "status": "success",
  "data": {
    "id": 42, "status": "PENDING", "service_type": "Jumpstart",
    "provider": null, "created_at": "2026-04-29T10:00:00Z"
  }
}
```

#### `POST /driver/requests/{id}/pay/chapa`
```json
// Request
{ "amount": 1500.00 }

// Response (200)
{ "status": "success", "data": { "checkout_url": "https://checkout.chapa.co/...", "tx_ref": "RH-42-abc123" } }
```

#### `POST /driver/requests/{id}/reviews`
```json
// Request
{ "rating": 5, "comment": "Excellent service!" }

// Response (201)
{ "status": "success", "message": "Review submitted." }
```

---

### 2.7 AI Troubleshooting

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 26 | `POST` | `/driver/ai/diagnose` | AI-powered vehicle diagnosis | Bearer |

```json
// Request
{ "symptoms": "Engine makes clicking sound when turning key", "vehicle_id": 5 }

// Response (200)
{
  "status": "success",
  "data": {
    "diagnosis": "Likely a dead battery or faulty starter motor.",
    "recommended_service": "Jumpstart",
    "urgency": "HIGH"
  }
}
```

---

### 2.8 Favorites

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 27 | `GET/POST` | `/driver/favorites/` | List / Add favorite provider | Bearer |
| 28 | `DELETE` | `/driver/favorites/{provider_id}` | Remove favorite | Bearer |

---

### 2.9 Notifications

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 29 | `GET` | `/driver/notifications/` | List notifications | Bearer |
| 30 | `PATCH` | `/driver/notifications/{id}/read` | Mark one as read | Bearer |
| 31 | `PATCH` | `/driver/notifications/read-all` | Mark all as read | Bearer |

---

### 2.10 Utilities

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 32 | `POST` | `/driver/utils/upload-url` | Get S3 presigned upload URL | Bearer |
| 33 | `POST` | `/driver/utils/upload` | Direct file upload | Bearer (multipart) |

---

### 2.11 Support & Disputes

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 34 | `GET/POST` | `/driver/support/threads` | List / Create support thread | Bearer |
| 35 | `GET/POST` | `/driver/support/threads/{thread_id}/messages` | List / Send messages | Bearer |

```json
// POST /driver/support/threads — Create Thread
// Request
{ "participant_id": 5, "thread_type": "SUPPORT", "subject": "Late arrival", "related_job_id": 42, "message": "Technician arrived 30 min late." }

// Response (201)
{ "status": "success", "data": { "thread_id": 1 } }
```

---

## 3. Provider App

### 3.1 Provider Authentication

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 36 | `POST` | `/provider/auth/register` | Register new provider | None |
| 37 | `POST` | `/provider/auth/login` | Login with phone + password | None |

#### `POST /provider/auth/register`
```json
// Request
{ "phone_number": "+251922334455", "full_name": "Haile Garages", "password": "garage_pass_123" }

// Response (201)
{ "status": "success", "data": { "user_id": 5, "access": "eyJ...", "refresh": "eyJ..." } }
```

#### `POST /provider/auth/login`
```json
// Request
{ "phone_number": "+251922334455", "password": "garage_pass_123" }

// Response (200)
{ "status": "success", "data": { "access": "eyJ...", "refresh": "eyJ...", "provider_id": 5, "verification_status": "APPROVED" } }
```

---

### 3.2 Onboarding

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 38 | `POST` | `/provider/onboarding/business` | Submit business details | Bearer |
| 39 | `POST` | `/provider/onboarding/location` | Set garage location (lat/lng) | Bearer |
| 40 | `POST` | `/provider/onboarding/submit-verification` | Submit docs for verification | Bearer |

#### `POST /provider/onboarding/business`
```json
// Request
{ "business_name": "Haile Auto", "business_type": "GARAGE", "tin_number": "1234567890" }
```

#### `POST /provider/onboarding/location`
```json
// Request
{ "latitude": 9.0192, "longitude": 38.7525, "address": "Bole, Addis Ababa" }
```

---

### 3.3 Dashboard

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 41 | `GET` | `/provider/dashboard/metrics` | KPI dashboard | Bearer |

```json
// Response (200)
{
  "status": "success",
  "data": {
    "total_jobs": 45, "completed_today": 3, "pending_jobs": 2,
    "revenue_today": "4500.00", "revenue_month": "85000.00",
    "avg_rating": 4.7, "total_reviews": 128
  }
}
```

---

### 3.4 Profile & Settings

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 42 | `GET/PATCH` | `/provider/profile/settings` | Business profile settings | Bearer |
| 43 | `PATCH` | `/provider/profile/availability` | Toggle online/offline | Bearer |
| 44 | `GET/PATCH` | `/provider/profile/notification-preferences` | Notification settings | Bearer |
| 45 | `POST` | `/provider/profile/change-password` | Change password | Bearer |

#### `PATCH /provider/profile/availability`
```json
// Request
{ "is_online": true }
// Response (200)
{ "status": "success", "data": { "is_online": true } }
```

---

### 3.5 Service Catalog

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 46 | `GET` | `/provider/services/categories` | List service categories | Bearer |
| 47 | `GET/POST` | `/provider/services/` | List / Add offered services | Bearer |
| 48 | `PUT/DELETE` | `/provider/services/{id}` | Update / Remove a service | Bearer |

#### `POST /provider/services/`
```json
// Request
{ "category_id": 2, "name": "Full Oil Change", "base_price": "500.00", "estimated_duration_minutes": 45 }
```

---

### 3.6 Technician Management

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 49 | `GET/POST` | `/provider/technicians/` | List / Create technician | Bearer |
| 50 | `GET/PUT/DELETE` | `/provider/technicians/{id}` | Technician detail/update/remove | Bearer |

#### `POST /provider/technicians/` — **V2 Enhanced** 🆕
Creates a technician AND auto-provisions a `TECHNICIAN` User account with a 6-digit PIN.
```json
// Request
{ "full_name": "Mike Smith", "phone_number": "+251911888999", "skills": ["Jumpstart", "Oil Change"] }

// Response (201) — PIN returned ONCE
{
  "status": "success",
  "data": {
    "id": 15, "user_id": 142, "full_name": "Mike Smith",
    "phone_number": "+251911888999", "skills": ["Jumpstart", "Oil Change"],
    "initial_pin": "184920"
  }
}
```

> [!CAUTION]
> `initial_pin` is returned **only once** on creation. The provider must securely relay this PIN to the technician. There is no way to retrieve it again — only reset via `change-password`.

---

### 3.7 Inventory (Spare Parts)

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 51 | `GET/POST` | `/provider/inventory/` | List / Add spare parts | Bearer |
| 52 | `PUT` | `/provider/inventory/{id}` | Update spare part | Bearer |
| 53 | `POST` | `/provider/inventory/{id}/deduct` | Manual stock deduction | Bearer |

#### `POST /provider/inventory/`
```json
// Request
{ "name": "Brake Pads", "part_number": "BP-2024", "quantity": 50, "unit_price": "350.00", "category_id": 3 }
```

---

### 3.8 Jobs (Service Request Queue)

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 54 | `GET` | `/provider/jobs/` | List incoming/active jobs | Bearer |
| 55 | `POST` | `/provider/jobs/{id}/accept` | Accept a job | Bearer |
| 56 | `POST` | `/provider/jobs/{id}/reject` | Reject a job | Bearer |
| 57 | `PATCH` | `/provider/jobs/{id}/status` | Update job status | Bearer |
| 58 | `POST` | `/provider/jobs/{id}/finalize` | Finalize and set final price | Bearer |
| 59 | `GET/POST` | `/provider/jobs/{id}/messages` | Job chat messages | Bearer |
| 60 | `POST` | `/provider/jobs/{id}/quotes` | Create a new quote (V2) 🆕 | Bearer |

#### `PATCH /provider/jobs/{id}/status`
```json
// Request
{ "status": "EN_ROUTE" }
// Valid statuses: ACCEPTED → EN_ROUTE → ARRIVED → IN_PROGRESS → DIAGNOSING → COMPLETED
```

#### `POST /provider/jobs/{id}/finalize`
```json
// Request
{ "final_price": 2500.00: "notes": "Oil change + filter replacement" }
```

---

### 3.9 Revenue

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 61 | `GET` | `/provider/revenue/transactions` | List revenue transactions | Bearer |
| 62 | `POST` | `/provider/revenue/walk-in` | Log walk-in (non-app) revenue | Bearer |
| 63 | `GET` | `/provider/revenue/export` | Export revenue as CSV | Bearer |

#### `POST /provider/revenue/walk-in`
```json
// Request
{ "amount": 1200.00, "description": "Walk-in tire change", "method": "CASH" }
```

---

### 3.10 Subscriptions

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 64 | `GET` | `/provider/subscriptions/status` | Subscription status | Bearer |
| 65 | `POST` | `/provider/subscriptions/submit-proof` | Submit payment proof | Bearer |
| 66 | `POST` | `/provider/subscriptions/pay` | Initiate subscription payment | Bearer |

---

### 3.11 Reviews

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 67 | `GET` | `/provider/reviews/` | List all reviews | Bearer |
| 68 | `POST` | `/provider/reviews/{id}/reply` | Reply to a review | Bearer |
| 69 | `POST` | `/provider/reviews/{id}/resolve` | Resolve a flagged review | Bearer |

---

### 3.12 Notifications

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 70 | `GET` | `/provider/notifications/` | List notifications | Bearer |
| 71 | `PATCH` | `/provider/notifications/{id}/read` | Mark one read | Bearer |
| 72 | `PATCH` | `/provider/notifications/read-all` | Mark all read | Bearer |

---

### 3.13 Utilities

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 73 | `POST` | `/provider/utils/upload-url` | S3 presigned URL | Bearer |
| 74 | `POST` | `/provider/utils/upload` | Direct upload (multipart) | Bearer |

---

### 3.14 Support & Disputes

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 75 | `GET/POST` | `/provider/support/threads` | List / Create thread | Bearer |
| 76 | `GET/POST` | `/provider/support/threads/{thread_id}/messages` | List / Send messages | Bearer |
| 77 | `PATCH` | `/provider/support/threads/{thread_id}/resolve` | Resolve thread | Bearer |

---

## 4. V2 — Technician Sub-Accounts

### Technician Login (PIN-based)

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 78 | `POST` | `/provider/auth/tech/login` | Login with phone + PIN | None |

#### `POST /provider/auth/tech/login`
```json
// Request
{ "phone_number": "+251911888999", "pin": "184920" }

// Success (200)
{
  "status": "success",
  "data": { "access": "eyJ...", "refresh": "eyJ..." }
}

// Error (401)
{ "status": "error", "message": "Invalid PIN or phone number." }
```

---

## 5. V2 — Quote Engine

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 79 | `POST` | `/provider/jobs/{id}/quotes` | Create quote for a job | Bearer (Provider/Tech) |
| 80 | `GET` | `/provider/quotes/{quote_id}` | Quote detail | Bearer |
| 81 | `POST` | `/provider/quotes/{quote_id}/items` | Add parts/labor line item | Bearer |
| 82 | `DELETE` | `/provider/quotes/{quote_id}/items/{item_id}` | Remove line item | Bearer |
| 83 | `POST` | `/provider/quotes/{quote_id}/submit` | Submit quote to driver | Bearer |
| 84 | `POST` | `/provider/quotes/{quote_id}/approve` | Driver approves quote | Bearer (Driver) |
| 85 | `POST` | `/provider/quotes/{quote_id}/reject` | Driver rejects quote | Bearer (Driver) |

### Quote Lifecycle
```
DRAFT → SENT → APPROVED / REJECTED / REVISED
```

#### `POST /provider/jobs/{id}/quotes` — Create Quote
```json
// Request
{ "notes": "Engine oil depleted, needs full replacement." }

// Response (201)
{ "status": "success", "data": { "id": 1, "status": "DRAFT", "job_id": 105, "total_amount": "0.00" } }
```

#### `POST /provider/quotes/{id}/items` — Add Line Item
```json
// Request
{
  "item_type": "PART",           // "PART" or "LABOR"
  "description": "5W-30 Motor Oil",
  "quantity": 2,
  "unit_price": "250.00",
  "spare_part_id": 14            // Optional: links to inventory
}

// Response (201)
{ "status": "success", "data": { "id": 5, "item_type": "PART", "description": "5W-30 Motor Oil", "quantity": 2, "unit_price": "250.00", "line_total": "500.00" } }
```

#### `POST /provider/quotes/{id}/submit`
```json
// Response (200)
{ "status": "success", "message": "Quote sent to driver for approval." }
```
**Side Effects:** Quote status → `SENT`, ServiceRequest status → `QUOTE_PENDING`, Driver receives FCM push notification.

#### `POST /provider/quotes/{id}/approve`
```json
// Response (200)
{ "status": "success", "message": "Quote approved." }
```
**Side Effects:** Quote status → `APPROVED`, ServiceRequest → `QUOTE_ACCEPTED`, Inventory auto-deducted for linked spare parts.

#### `POST /provider/quotes/{id}/reject`
```json
// Request
{ "rejection_reason": "Too expensive, will find another provider." }

// Response (200)
{ "status": "success", "message": "Quote rejected." }
```

---

## 6. V2 — Technician App Endpoints

All endpoints below require a **Technician** JWT.

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 86 | `GET` | `/provider/tech/profile` | Technician's own profile | Bearer (Tech) |
| 87 | `GET` | `/provider/tech/jobs` | Active jobs assigned to tech's provider | Bearer (Tech) |
| 88 | `GET` | `/provider/tech/jobs/history` | Completed job history | Bearer (Tech) |
| 89 | `PATCH` | `/provider/tech/jobs/{id}/status` | Update job status | Bearer (Tech) |

#### `GET /provider/tech/profile`
```json
// Response (200)
{
  "status": "success",
  "data": {
    "id": 15, "user_id": 142, "full_name": "Mike Smith",
    "phone_number": "+251911888999",
    "skills": ["Jumpstart", "Oil Change"],
    "provider": { "id": 5, "business_name": "Haile Auto" }
  }
}
```

#### `GET /provider/tech/jobs`
```json
// Response (200)
{
  "status": "success",
  "data": [
    {
      "id": 42, "status": "ARRIVED", "service_type": "Oil Change",
      "driver": { "name": "Abebe", "phone": "+251911..." },
      "vehicle": { "make": "Toyota", "model": "Corolla", "plate": "AA-12345" },
      "created_at": "2026-04-29T08:00:00Z"
    }
  ]
}
```

#### `PATCH /provider/tech/jobs/{id}/status`
```json
// Request
{ "status": "DIAGNOSING" }

// Response (200)
{ "status": "success", "message": "Status updated to DIAGNOSING." }
```

**Valid Technician Status Transitions:**
| From | Allowed Next |
|------|-------------|
| `ARRIVED` | `IN_PROGRESS`, `DIAGNOSING` |
| `DIAGNOSING` | `QUOTE_PENDING` |
| `QUOTE_ACCEPTED` | `IN_PROGRESS` |
| `IN_PROGRESS` | `COMPLETED` |

---

## 7. V2 — Analytics Dashboard

Provider-only endpoints for business intelligence.

| # | Method | Endpoint | Description | Auth |
|---|--------|----------|-------------|------|
| 90 | `GET` | `/provider/analytics/revenue` | Revenue breakdown | Bearer (Provider) |
| 91 | `GET` | `/provider/analytics/top-parts` | Top selling spare parts | Bearer (Provider) |
| 92 | `GET` | `/provider/analytics/technicians` | Technician performance KPIs | Bearer (Provider) |

#### `GET /provider/analytics/revenue`
**Query Params:** `period` (string: `7d`, `30d`, `90d`, `1y` — default `30d`)
```json
// Response (200)
{
  "status": "success",
  "data": {
    "total_revenue": "154000.00",
    "by_method": [
      { "method": "CASH", "total": "54000.00" },
      { "method": "CHAPA", "total": "100000.00" }
    ],
    "daily_trend": [
      { "date": "2026-04-28", "amount": "4500.00" },
      { "date": "2026-04-29", "amount": "3200.00" }
    ]
  }
}
```

#### `GET /provider/analytics/top-parts`
```json
// Response (200)
{
  "status": "success",
  "data": [
    { "part_name": "Brake Pads", "times_sold": 45, "revenue_generated": "15750.00" },
    { "part_name": "Oil Filter", "times_sold": 38, "revenue_generated": "3800.00" }
  ]
}
```

#### `GET /provider/analytics/technicians`
```json
// Response (200)
{
  "status": "success",
  "data": [
    {
      "technician_id": 15, "name": "Mike Smith",
      "jobs_completed": 28, "jobs_in_progress": 2,
      "quotes_sent": 25, "quotes_approved": 22,
      "total_revenue": "85000.00",
      "avg_completion_time_hours": 2.3
    }
  ]
}
```

---

## 8. Legacy / Shared Endpoints

> [!WARNING]
> These endpoints were part of the original V1 API and may be **deprecated** in future versions. New integrations should prefer the namespaced Driver/Provider endpoints above.

### 8.1 Legacy Auth (`/api/v1/auth/`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/auth/register/` | Generic registration |
| `POST` | `/auth/login/` | Generic login |
| `POST` | `/auth/logout/` | Generic logout |
| `POST` | `/auth/token/refresh/` | Refresh JWT |
| `POST` | `/auth/otp/request/` | Request OTP |
| `POST` | `/auth/otp/verify/` | Verify OTP |
| `POST` | `/auth/password/reset/request/` | Password reset request |
| `POST` | `/auth/password/reset/confirm/` | Password reset confirm |

### 8.2 Legacy Users (`/api/v1/users/`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET/PATCH` | `/users/profile/` | User profile |
| `GET` | `/users/car-makes/` | List car makes |
| `GET` | `/users/providers/{id}/` | Provider detail |
| `GET` | `/users/providers/{id}/prices/` | Provider prices |

### 8.3 Legacy Services (`/api/v1/services/`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/services/categories/` | Service categories |
| `GET/POST` | `/services/requests/` | Service requests |
| `GET` | `/services/requests/{id}/` | Request detail |
| `POST` | `/services/requests/{id}/cancel/` | Cancel request |
| `POST` | `/services/requests/{id}/resubmit/` | Resubmit |
| `POST` | `/services/requests/{id}/review/` | Submit review |
| `GET` | `/services/incoming/` | Provider incoming requests |
| `POST` | `/services/requests/{id}/accept/` | Accept request |
| `POST` | `/services/requests/{id}/reject/` | Reject request |
| `PATCH` | `/services/requests/{id}/status/` | Update status |
| `GET` | `/services/nearby-providers/` | Nearby providers |
| `GET/POST` | `/services/appointments/` | Appointments |
| `GET` | `/services/appointments/{id}/` | Appointment detail |
| `POST` | `/services/appointments/{id}/confirm/` | Confirm appointment |
| `POST` | `/services/appointments/{id}/reject/` | Reject appointment |
| `GET/POST` | `/services/favorites/` | Favorites |
| `DELETE` | `/services/favorites/{id}/` | Remove favorite |
| `GET/POST` | `/services/prices/` | Prices |
| `PUT/DELETE` | `/services/prices/{id}/` | Update/delete price |

### 8.4 Legacy Inventory (`/api/v1/inventory/`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/inventory/categories/` | Part categories |
| `GET/POST` | `/inventory/parts/` | Spare parts |
| `GET/PUT/DELETE` | `/inventory/parts/{id}/` | Part detail |

### 8.5 Other Legacy

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/ai/troubleshoot/` | AI troubleshoot |
| `GET` | `/ai/troubleshoot/history/` | AI history |
| `GET` | `/notifications/` | Notifications |
| `PATCH` | `/notifications/{id}/read/` | Mark read |
| `PATCH` | `/notifications/read-all/` | Mark all read |
| `POST` | `/subscriptions/initiate/` | Initiate payment |
| `POST` | `/subscriptions/webhook/` | Chapa webhook |
| `GET` | `/subscriptions/status/` | Subscription status |
| `GET` | `/subscriptions/history/` | Payment history |

---

## 9. Admin Analytics

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `GET` | `/analytics/admin/providers/pending/` | Pending provider verifications | Admin |
| `POST` | `/analytics/admin/providers/{id}/verify/` | Verify a provider | Admin |
| `GET` | `/analytics/admin/requests/` | Monitor all requests | Admin |
| `GET` | `/analytics/admin/reports/` | Generate reports | Admin |
| `POST` | `/analytics/admin/announcements/` | Broadcast announcement | Admin |
| `GET` | `/analytics/admin/dashboard/` | Admin dashboard KPIs | Admin |
| `GET` | `/analytics/provider/` | Provider analytics summary | Provider |

---

## 10. Webhooks

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `POST` | `/webhooks/chapa` | Chapa payment callback | None (verified by Chapa signature) |

```json
// Chapa sends:
{ "event": "charge.success", "tx_ref": "RH-42-abc123", "status": "success", "amount": 1500, "currency": "ETB" }
```

---

## 11. State Machine Reference

### ServiceRequest Status Flow
```
PENDING
  ├→ ACCEPTED
  │    ├→ EN_ROUTE
  │    │    └→ ARRIVED
  │    │         ├→ IN_PROGRESS
  │    │         │    └→ COMPLETED
  │    │         └→ DIAGNOSING          ← V2
  │    │              └→ QUOTE_PENDING  ← V2
  │    │                   └→ QUOTE_ACCEPTED  ← V2
  │    │                        └→ IN_PROGRESS
  │    │                             └→ COMPLETED
  │    └→ CANCELLED
  ├→ REJECTED
  └→ CANCELLED
```

### Quote Status Flow
```
DRAFT → SENT → APPROVED / REJECTED / REVISED
```

### Support Thread Status Flow
```
OPEN → RESOLVED → CLOSED
```

---

## 12. Error Codes

| HTTP Code | Error Code | Meaning |
|-----------|------------|---------|
| 400 | `BAD_REQUEST` | Invalid input / validation failed |
| 400 | `PHONE_EXISTS` | Phone number already registered |
| 400 | `INVALID_TRANSITION` | Invalid status transition |
| 401 | `UNAUTHORIZED` | Missing or expired token |
| 403 | `FORBIDDEN` | Insufficient permissions |
| 404 | `NOT_FOUND` | Resource does not exist |
| 409 | `CONFLICT` | Duplicate resource |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `SERVER_ERROR` | Internal error |

---

## 13. Pagination & Filtering

Paginated endpoints return:
```json
{
  "status": "success",
  "data": {
    "count": 100,
    "next": "https://roadhero.online/api/v1/.../...?page=2",
    "previous": null,
    "results": [...]
  }
}
```

**Common Query Params:**
| Param | Type | Description |
|-------|------|-------------|
| `page` | int | Page number (default: 1) |
| `page_size` | int | Items per page (default: 20, max: 100) |
| `status` | string | Filter by status |
| `search` | string | Search term |
| `ordering` | string | Sort field (prefix `-` for desc) |

---

## 14. Changelog vs Previous Version

### 🆕 New in V2

| Change | Details |
|--------|---------|
| **Technician Sub-Accounts** | New `TECHNICIAN` user role, PIN-based auth at `/provider/auth/tech/login` |
| **Quote Engine** | Full CRUD under `/provider/quotes/` with inventory automation |
| **Extended State Machine** | 3 new statuses: `DIAGNOSING`, `QUOTE_PENDING`, `QUOTE_ACCEPTED` |
| **Technician Endpoints** | `/provider/tech/` namespace for mechanic-facing app |
| **Advanced Analytics** | Revenue breakdown, top parts, tech performance under `/provider/analytics/` |
| **Auto-Inventory Deduction** | Spare parts atomically deducted on quote approval |
| **Auto-User Provisioning** | Creating a technician now auto-creates a User + cryptographic PIN |

### ⚠️ Breaking Changes
| Change | Impact |
|--------|--------|
| `User.Role` enum expanded | Added `TECHNICIAN`. Existing code filtering on role should handle gracefully. |
| `ServiceRequest.Status` enum expanded | Added `DIAGNOSING`, `QUOTE_PENDING`, `QUOTE_ACCEPTED`. Frontend status displays must handle new values. |
| `Technician` model has new `user` field | Nullable (`null=True`). Existing technicians without a user account continue to work. |

### 📝 Existing Docs Missing (Now Covered)
- Driver Support & Disputes endpoints
- Provider Support & Disputes endpoints
- Admin Analytics endpoints
- All V2 endpoints (Quotes, Tech App, Analytics)
