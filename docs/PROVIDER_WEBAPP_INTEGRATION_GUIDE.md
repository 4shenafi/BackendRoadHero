# Provider / Garage Web App — Integration Guide

> **Version:** 2.0 | **Last Updated:** May 2026 | **Platform:** React (recommended)

---

## Table of Contents

1. [Platform Overview](#1-platform-overview)
2. [Architecture Understanding](#2-architecture-understanding)
3. [User Roles & Permissions](#3-user-roles--permissions)
4. [Authentication & Onboarding](#4-authentication--onboarding)
5. [Dashboard](#5-dashboard)
6. [Profile & Settings](#6-profile--settings)
7. [Service Catalog](#7-service-catalog)
8. [Technician Management](#8-technician-management)
9. [Inventory Management](#9-inventory-management)
10. [Job Queue & Lifecycle](#10-job-queue--lifecycle)
11. [Quote Engine](#11-quote-engine)
12. [In-Job Messaging](#12-in-job-messaging)
13. [Revenue Journal](#13-revenue-journal)
14. [Availability & Scheduling](#14-availability--scheduling)
15. [Subscriptions & Billing](#15-subscriptions--billing)
16. [Reviews](#16-reviews)
17. [Analytics](#17-analytics)
18. [Notifications](#18-notifications)
19. [Support & Disputes](#19-support--disputes)
20. [File Uploads](#20-file-uploads)
21. [State Machine Reference](#21-state-machine-reference)
22. [Cross-Role Coordination](#22-cross-role-coordination)
23. [Error Handling](#23-error-handling)
24. [Entity Relationships](#24-entity-relationships)
25. [Permissions Matrix](#25-permissions-matrix)
26. [Frontend Architecture Recommendations](#26-frontend-architecture-recommendations)
27. [Common Mistakes](#27-common-mistakes)
28. [Implementation Roadmap](#28-implementation-roadmap)

---

## 1. Platform Overview

### What is RoadHero?

RoadHero is an **Ethiopian roadside assistance marketplace**. It connects drivers with vehicle problems to nearby service providers (garages, towing companies, mobile mechanics). The Provider Web App is the **business operations hub** — where garage owners manage everything from incoming job requests to inventory, staff, revenue, and analytics.

### How the Platform Works

```
         DRIVER (Mobile)                PROVIDER (Web App — YOU)           TECHNICIAN (Mobile)
              │                                │                                │
  1. Requests help ─────────────────────────▶  │                                │
              │                     2. Sees in job queue                         │
              │                     3. Accepts + assigns tech ──────────────────▶│
              │                                │                     4. Goes to location
  5. Tracks live    ◀──────────────────────────┤◀───────────────────────────────┤
              │                     6. Creates quote                             │
  7. Approves quote ───────────────────────────▶                                │
              │                                │                     8. Performs repair
              │                     9. Finalizes job ───────────────────────────▶│
 10. Pays ─────────────────────────────────────▶                                │
 11. Reviews ──────────────────────────────────▶                                │
```

### The Provider's Responsibilities

As a provider/garage, you:

- **Receive** emergency and scheduled requests from nearby drivers
- **Accept or reject** incoming jobs
- **Assign technicians** to jobs
- **Create itemized quotes** after diagnosis
- **Track job progress** through status updates
- **Finalize jobs** with payment collection
- **Manage** your technician staff
- **Manage** spare parts inventory (with auto-deduction)
- **Track revenue** (both platform and walk-in)
- **Set availability** schedules and closures
- **Respond** to driver reviews
- **Maintain** a subscription for platform access

### Key Business Concepts

| Concept | Description |
|---------|-------------|
| **ServiceRequest (Job)** | A driver's request for help — the core transaction |
| **Broadcast** | System sends job to multiple nearby providers. First to accept wins. |
| **Quote** | Itemized price breakdown (parts + labor + fees) for driver approval |
| **Technician** | Your staff member. Has their own login (phone + PIN) and mobile app. |
| **ProviderService** | A service in your catalog (e.g., "Oil Change — 800 ETB") |
| **Revenue Transaction** | Income record — from platform jobs or walk-in customers |
| **Subscription** | Monthly/annual fee to stay active on the platform |
| **Availability Slot** | Weekly schedule (Mon 08:00-18:00) controlling appointment booking |
| **Unavailability Date** | One-off closure (holiday, maintenance) blocking scheduling |

---

## 2. Architecture Understanding

### API Base URL

```
Production:  https://roadhero.online/api/v1/provider/
Staging:     https://staging.roadhero.online/api/v1/provider/
Local:       http://localhost:8000/api/v1/provider/
```

All provider endpoints are under `/api/v1/provider/`. Every request requires `Authorization: Bearer <token>` unless stated otherwise.

### Response Format

**Success:**
```json
{
  "success": true,
  "message": "Operation successful.",
  "data": { ... }
}
```

**Error:**
```json
{
  "success": false,
  "message": "Human-readable error description.",
  "error_code": "MACHINE_READABLE_CODE"
}
```

### Authentication

- **JWT Access Token** — Short-lived (~60 min), sent in `Authorization: Bearer <token>` header
- **JWT Refresh Token** — Long-lived (~7 days), used to get new access tokens
- On 401: Refresh the token automatically. If refresh fails → force re-login.

### Pagination

Most list endpoints are paginated:
```json
{
  "count": 128,
  "next": "https://roadhero.online/api/v1/provider/jobs/?page=2",
  "previous": null,
  "results": [ ... ]
}
```

Small collections (technicians, services) may return unpaginated arrays.

---

## 3. User Roles & Permissions

### Provider (SERVICE_PROVIDER)

- Full access to all `/api/v1/provider/` endpoints
- Can create, manage, and delete technicians
- Can accept/reject jobs, create quotes, finalize
- Must have active subscription (or trial) to receive jobs
- Must complete onboarding and be admin-verified

### Technician (TECHNICIAN)

- Created by a provider — gets own User account with phone + 6-digit PIN
- Has limited access via `/api/v1/provider/tech/` endpoints only
- Can view assigned jobs, update job status
- Cannot create quotes, manage inventory, or access financial data
- See the [Technician Guide](TECHNICIAN_WEBAPP_INTEGRATION_GUIDE.md) for details

### Driver (DRIVER)

- Uses completely separate `/api/v1/driver/` APIs
- Creates requests that appear in your job queue
- Approves/rejects your quotes
- Pays for services

### Admin (ADMIN)

- Verifies provider accounts
- Monitors platform activity
- Cannot access provider-specific endpoints

### Account Status Lifecycle

```
REGISTRATION → INCOMPLETE_ONBOARDING → PENDING (verification) → APPROVED → ACTIVE
                                                               → REJECTED
                                                               → SUSPENDED

APPROVED + Subscription expired → EXPIRED
APPROVED + Subscription active  → ACTIVE
APPROVED + Trial period         → TRIAL
```

| Status | Can Receive Jobs? | What to Show |
|--------|-------------------|--------------|
| INCOMPLETE_ONBOARDING | No | Onboarding wizard |
| PENDING | No | "Awaiting admin verification" |
| REJECTED | No | "Verification rejected. Contact support." |
| TRIAL | Yes | Dashboard with trial countdown |
| ACTIVE | Yes | Full dashboard |
| EXPIRED | No | "Subscription expired. Renew to continue." |
| SUSPENDED | No | "Account suspended. Contact support." |

---

## 4. Authentication & Onboarding

### Registration

```
POST /api/v1/provider/auth/register
Content-Type: application/json
```

**No auth required.**

```json
{
  "full_name": "Kassa Auto Garage",
  "phone_number": "+251911234567",
  "email": "info@kassagarage.et",
  "password": "GarageSecure2024!",
  "service_category_ids": [1, 2, 3],
  "device_token": "fcm_token_for_push"
}
```

| Field | Required | Notes |
|-------|----------|-------|
| `full_name` | Yes | Owner/business name |
| `phone_number` | Yes | Ethiopian format +251... |
| `password` | Yes | Min 8 characters |
| `email` | No | For notifications and communication |
| `service_category_ids` | No | Pre-select service categories |
| `device_token` | No | FCM token for push notifications |

**Response (201):**
```json
{
  "success": true,
  "data": {
    "token": "eyJ...",
    "refresh": "eyJ...",
    "account_status": "INCOMPLETE_ONBOARDING",
    "onboarding_step": 1,
    "user": {
      "id": 10,
      "phone_number": "+251911234567",
      "full_name": "Kassa Auto Garage",
      "role": "SERVICE_PROVIDER"
    }
  }
}
```

> **Frontend:** Store tokens securely. Check `account_status` — if `INCOMPLETE_ONBOARDING`, redirect to onboarding wizard at the returned `onboarding_step`.

### Login

```
POST /api/v1/provider/auth/login
```

```json
{
  "phone_number": "+251911234567",
  "password": "GarageSecure2024!",
  "device_token": "fcm_token"
}
```

**Response:**
```json
{
  "data": {
    "token": "...",
    "refresh": "...",
    "account_status": "ACTIVE",
    "onboarding_step": 4,
    "user": { ... }
  }
}
```

> **Frontend:** Route based on `account_status`:
> - `INCOMPLETE_ONBOARDING` → Onboarding wizard
> - `PENDING` → Waiting screen
> - `REJECTED` → Rejection message
> - `EXPIRED` → Subscription renewal
> - `TRIAL` / `ACTIVE` → Dashboard

### Onboarding Wizard (4 Steps)

After registration, the provider must complete onboarding:

#### Step 1: Account Created (done during registration)

#### Step 2: Business Details

```
GET /api/v1/provider/onboarding/business     → View current
PUT /api/v1/provider/onboarding/business     → Save
```

```json
{
  "business_name": "Kassa Auto Garage & Towing",
  "business_type": "GARAGE",
  "phone_number": "+251911234567",
  "email": "info@kassagarage.et",
  "description": "Full-service auto garage specializing in engine repair."
}
```

#### Step 3: Location

```
GET /api/v1/provider/onboarding/location     → View current
PUT /api/v1/provider/onboarding/location     → Save
```

```json
{
  "latitude": 9.0192,
  "longitude": 38.7525,
  "address": "Bole Sub City, Woreda 03, Addis Ababa",
  "operating_hours": "Mon-Sat 7:00-19:00"
}
```

> **Frontend:** Use a map picker to set coordinates. Reverse-geocode for address.

#### Step 4: Submit Verification Documents

```
POST /api/v1/provider/onboarding/submit-verification
```

```json
{
  "business_license_url": "https://s3.../license.pdf",
  "id_document_url": "https://s3.../id.jpg"
}
```

> Upload files first using `/utils/upload-url`, then pass the returned URLs here.

After Step 4, account goes to `PENDING` status, awaiting admin verification.

---

## 5. Dashboard

```
GET /api/v1/provider/dashboard/metrics
```

**Response includes:**
- Today's job count, revenue, pending actions
- Active jobs count
- Average rating
- Subscription status and days remaining
- Recent activity feed

> **Frontend:** This is your main landing page. Show key metrics as cards. Refresh on focus or every 60 seconds.

---

## 6. Profile & Settings

### Profile Settings

```
GET  /api/v1/provider/profile/settings
PATCH /api/v1/provider/profile/settings
```

Updateable fields: `business_name`, `description`, `email`, `phone_number`, `logo_url`, `cover_photo_url`

### Availability Toggle (Online/Offline)

```
GET  /api/v1/provider/profile/availability
PATCH /api/v1/provider/profile/availability
```

```json
{ "is_online": true }
```

> **Critical:** When offline, the provider will NOT receive new job requests. Show a prominent toggle in the header.

**Business Rules:**
- Cannot go online if subscription is expired
- Going offline does NOT cancel active jobs

### Notification Preferences

```
GET  /api/v1/provider/profile/notification-preferences
PATCH /api/v1/provider/profile/notification-preferences
```

```json
{
  "new_jobs": true,
  "quotes": true,
  "reviews": true,
  "system": false
}
```

### Change Password

```
POST /api/v1/provider/profile/change-password
```

```json
{
  "current_password": "OldPass123!",
  "new_password": "NewPass456!"
}
```

---

## 7. Service Catalog

Providers maintain a catalog of services they offer. Drivers see this when browsing providers.

### List Categories

```
GET /api/v1/provider/services/categories
```

Returns platform-wide categories (Towing, Engine Repair, Battery, etc.). Use these to tag your services.

### List My Services

```
GET /api/v1/provider/services/
```

### Add Service

```
POST /api/v1/provider/services/
```

```json
{
  "name": "Engine Diagnostic Scan",
  "description": "Full OBD-II diagnostic scan with report",
  "category_id": 1,
  "price": 800.00,
  "duration_minutes": 45,
  "is_active": true
}
```

### Update Service

```
PATCH /api/v1/provider/services/{id}
```

```json
{ "price": 950.00, "is_active": false }
```

> Setting `is_active: false` hides the service from drivers without deleting it.

### Delete Service

```
DELETE /api/v1/provider/services/{id}
```

---

## 8. Technician Management

Technicians are your field staff. When you add a technician, the system creates a User account with role=TECHNICIAN and a 6-digit PIN for login.

### List Technicians

```
GET /api/v1/provider/technicians/
```

**Response item:**
```json
{
  "id": 3,
  "full_name": "Dawit Haile",
  "phone_number": "+251922334455",
  "specialties": ["Engine Repair", "Electrical"],
  "photo_url": "",
  "rating": 4.5,
  "jobs_completed": 28,
  "is_active": true,
  "current_status": "AVAILABLE",
  "current_job": null
}
```

### Technician Statuses

| Status | Meaning |
|--------|---------|
| `AVAILABLE` | Ready for assignment |
| `EN_ROUTE` | Driving to job location |
| `ON_JOB` | Working on a job |
| `BREAK` | On break |
| `OFF_DUTY` | Not working |

### Add Technician

```
POST /api/v1/provider/technicians/
```

```json
{
  "full_name": "Dawit Haile",
  "phone_number": "+251922334455",
  "pin": "123456",
  "specialties": ["Engine Repair", "Electrical"]
}
```

> **Important:** The `pin` is the technician's login password. Share it with them securely. They log in at `/auth/tech/login` with phone + PIN.

### Update Technician

```
PUT /api/v1/provider/technicians/{id}
```

### Delete Technician (Soft)

```
DELETE /api/v1/provider/technicians/{id}
```

Deactivates the technician account. They can no longer log in.

---

## 9. Inventory Management

Track spare parts stock. Inventory items can be linked to quote line items, enabling auto-deduction on job completion.

### List / Search

```
GET /api/v1/provider/inventory/
GET /api/v1/provider/inventory/?search=brake+pad
```

### Add Part

```
POST /api/v1/provider/inventory/
```

```json
{
  "name": "Brake Pad Set (Front)",
  "sku": "BP-FRONT-001",
  "category_id": 1,
  "quantity": 25,
  "unit_price": 1200.00,
  "min_stock_level": 5,
  "compatible_makes": [1, 2]
}
```

### Get Detail / Update

```
GET /api/v1/provider/inventory/{id}
PUT /api/v1/provider/inventory/{id}
```

### Deduct Stock

```
PATCH /api/v1/provider/inventory/{id}/deduct
```

```json
{
  "quantity": 2,
  "reason": "Used in Job #42"
}
```

> **Business rule:** Cannot deduct more than available quantity. Returns error `INSUFFICIENT_STOCK`.

### Delete Part

```
DELETE /api/v1/provider/inventory/{id}
```

> **Frontend:** Highlight parts below `min_stock_level` with a warning badge.

---

## 10. Job Queue & Lifecycle

This is the **most critical section**. Jobs are the core revenue-generating unit.

### Job = ServiceRequest

When a driver creates a ServiceRequest and your garage is nearby/selected, it appears as a **job** in your queue.

### Listing Jobs

```
GET /api/v1/provider/jobs/
GET /api/v1/provider/jobs/?status=PENDING         → New incoming requests
GET /api/v1/provider/jobs/?status=ACCEPTED         → Accepted, awaiting dispatch
GET /api/v1/provider/jobs/?status=EN_ROUTE         → Technician en route
GET /api/v1/provider/jobs/?status=IN_PROGRESS      → Work ongoing
GET /api/v1/provider/jobs/?status=COMPLETED        → Done
GET /api/v1/provider/jobs/?status=scheduled        → Upcoming appointments
```

**Response item:**
```json
{
  "id": 42,
  "driver": { "full_name": "Abebe K.", "phone_number": "+251912345678" },
  "vehicle": { "make": "Toyota", "model": "Corolla", "plate": "AA-3-12345" },
  "category": "Engine Repair",
  "status": "PENDING",
  "description": "Engine overheating",
  "is_scheduled": false,
  "scheduled_time": null,
  "location": { "lat": 9.005, "lng": 38.763, "address": "Bole Road" },
  "created_at": "2026-05-15T10:00:00Z"
}
```

### Accept Job

```
POST /api/v1/provider/jobs/{id}/accept
```

```json
{
  "technician_id": 3,
  "eta_minutes": 25
}
```

| Field | Required | Notes |
|-------|----------|-------|
| `technician_id` | No | Assign immediately or later |
| `eta_minutes` | No | Estimated arrival time shown to driver |

> **Business logic:** Accepting a job transitions it from PENDING → ACCEPTED. The driver gets a push notification with your ETA. You must have an active subscription.

### Reject Job

```
POST /api/v1/provider/jobs/{id}/reject
```

```json
{
  "reason": "No available technicians at this time"
}
```

### Status Updates

```
PATCH /api/v1/provider/jobs/{id}/status
```

```json
{ "status": "EN_ROUTE" }
```

**Valid status progression (provider/tech can set):**

```
ACCEPTED → EN_ROUTE → ARRIVED → DIAGNOSING → IN_PROGRESS → (finalize)
                                     │
                                     ▼
                              QUOTE_PENDING (automatic when quote submitted)
```

Each status change triggers a push notification to the driver.

### Finalize Job

```
POST /api/v1/provider/jobs/{id}/finalize
```

```json
{
  "total_amount_collected": 2500.00,
  "payment_method": "CASH",
  "notes": "Replaced alternator belt. Old belt was cracked."
}
```

> **Note for the Frontend App:** Even if a strictly calculated Quote was already approved by the Driver, this API requires `total_amount_collected` to formally confirm exact accounting limits. The UI should automatically extract `quote.total_amount` and pre-fill the input box so the Provider doesn't have to type it manually. They just click "Confirm & Finalize"—but the payload behind the scenes will securely send that number down to the backend!

> **This completes the job.** Transitions status to COMPLETED. Creates a revenue transaction automatically. Driver gets a "Job complete" notification.

**Business rules:**
- Job must be in IN_PROGRESS or QUOTE_ACCEPTED status
- `total_amount_collected` required
- `payment_method`: CASH, CHAPA, TELEBIRR, CBE, MANUAL

### Create Quote on Job

```
POST /api/v1/provider/jobs/{id}/quotes
```

```json
{
  "notes": "Alternator needs full replacement.",
  "valid_until": "2026-06-01T18:00:00+03:00"
}
```

Returns the created quote ID. Then add line items separately (see Quote Engine).

---

## 11. Quote Engine

Quotes are itemized cost breakdowns sent to drivers for approval.

### Quote Lifecycle

```
DRAFT ──▶ SENT ──▶ APPROVED ──▶ FINALIZED (on job completion)
                 │
                 ▼
              REJECTED ──▶ REVISED ──▶ SENT (re-submit)
                                    │
                                    ▼
                                 EXPIRED (if valid_until passes)
```

> **CRITICAL WARNING:** The Driver CANNOT review or approve a `DRAFT` quote. If the driver tries to approve a draft quote, they will get a `404 NOT_FOUND` error. You *must* submit the quote first via `POST /api/v1/provider/quotes/{id}/submit`.

### Get Quote Detail

```
GET /api/v1/provider/quotes/{id}
```

**Response:**
```json
{
  "id": 7,
  "job_id": 42,
  "status": "DRAFT",
  "version": 1,
  "notes": "Alternator replacement needed.",
  "total_labor": 1000.00,
  "total_parts": 1850.00,
  "total_fees": 0,
  "discount": 0,
  "total_amount": 2850.00,
  "transparency_score": 70,
  "items": [],
  "expires_at": null
}
```

### Add Line Items

```
POST /api/v1/provider/quotes/{id}/items
```

**Part item:**
```json
{
  "item_type": "PART",
  "description": "Alternator Belt",
  "quantity": 1,
  "unit_price": 850.00,
  "spare_part_id": 15
}
```

**Labor item:**
```json
{
  "item_type": "LABOR",
  "description": "Alternator replacement labor (2 hours)",
  "quantity": 2,
  "unit_price": 500.00
}
```

**Item types:** `PART`, `LABOR`, `FEE`, `DISCOUNT`, `CUSTOM`

> **INVENTORY & PRICING RULES:** 
> 1. **Auto-Deduction:** When a `PART` item references a `spare_part_id`, the system creates a "Soft Lock" on that inventory. When the quote is approved, the inventory is auto-deducted (Hard Deduction).
> 2. **Auto-Tallied Totals:** You cannot manually set a "final price" for a Quote. The backend `QuoteEngine` automatically computes the final `total_amount` by iterating through and summing up all the `PART`, `LABOR`, and `FEE` items, and appending `DISCOUNT`s. This auto-computed `total_amount` is exclusively what the driver is charged during the final checkout.

### Remove Line Item

```
DELETE /api/v1/provider/quotes/{id}/items/{item_id}
```

### Submit Quote to Driver

```
POST /api/v1/provider/quotes/{id}/submit
```

Transitions quote from DRAFT → SENT. The service request status changes to QUOTE_PENDING. Driver receives a push notification.

### What Happens After Submission

| Driver Action | Quote Status | Request Status | What You See |
|--------------|--------------|----------------|--------------|
| Approves | APPROVED | QUOTE_ACCEPTED | "Quote approved — proceed with work" |
| Rejects | REJECTED | QUOTE_PENDING | "Quote rejected" + optional counter_offer amount |
| No response | EXPIRED | unchanged | Quote expired |

> **Frontend:** Poll the quote detail or listen for push notifications to detect driver response. Show driver's counter-offer if provided.

### Transparency Score

The system auto-calculates a 0-100 trust score:
- +30: Multiple line items (itemized)
- +20: Parts are named and sourced
- +20: Provider has 10+ completed jobs
- +20: No dispute history
- +10: Fast response time

Show this score to build driver trust.

---

## 12. In-Job Messaging

Real-time chat between provider and driver during active jobs.

### Get Messages

```
GET /api/v1/provider/jobs/{id}/messages
```

### Send Message

```
POST /api/v1/provider/jobs/{id}/messages
```

```json
{
  "content": "We've started working on your vehicle. Estimated 2 hours."
}
```

**Rules:**
- Messaging only available during active job statuses (ACCEPTED through IN_PROGRESS)
- Cannot send messages to completed/cancelled jobs
- Empty messages are rejected

> **Frontend:** Implement as a simple chat UI within the job detail view. Poll every 10-15 seconds for new messages.

---

## 13. Revenue Journal

Track all income — both platform jobs and walk-in customers.

### List Transactions

```
GET /api/v1/provider/revenue/transactions
GET /api/v1/provider/revenue/transactions?date_from=2026-05-01&date_to=2026-05-31
GET /api/v1/provider/revenue/transactions?type=WALK_IN
```

**Transaction types:**
- `APP` — Revenue from platform jobs (auto-created on finalization)
- `WALK_IN` — Manually logged walk-in customer revenue

### Log Walk-in Revenue

```
POST /api/v1/provider/revenue/walk-in
```

```json
{
  "amount": 3500.00,
  "description": "Oil change and filter replacement",
  "customer_name": "Yohannes Tekle",
  "payment_method": "CASH"
}
```

> Walk-in logging helps providers track total business revenue, not just platform revenue.

### Export CSV

```
GET /api/v1/provider/revenue/export?date_from=2026-05-01&date_to=2026-05-31
```

Returns a CSV file download. Useful for accounting.

---

## 14. Availability & Scheduling

Controls when drivers can book scheduled appointments with your garage.

### Weekly Availability Slots

```
GET  /api/v1/provider/availability/         → List all slots
POST /api/v1/provider/availability/         → Add a slot
DELETE /api/v1/provider/availability/{id}/  → Remove a slot
```

**Add slot:**
```json
{
  "day_of_week": 0,
  "open_time": "08:00",
  "close_time": "18:00",
  "is_available": true,
  "max_concurrent_jobs": 5
}
```

| Field | Description |
|-------|-------------|
| `day_of_week` | 0=Monday, 1=Tuesday, ..., 6=Sunday |
| `open_time` | Opening time (HH:MM) |
| `close_time` | Closing time (HH:MM) |
| `is_available` | Whether accepting appointments in this slot |
| `max_concurrent_jobs` | Maximum simultaneous bookings |

> Multiple slots per day allowed (e.g., morning + afternoon with lunch break).

### Unavailability Dates (Closures)

```
GET  /api/v1/provider/availability/unavailable/     → List closures
POST /api/v1/provider/availability/unavailable/     → Add closure
DELETE /api/v1/provider/availability/unavailable/{id}/ → Remove
```

**Add closure:**
```json
{
  "date": "2026-06-15",
  "reason": "Public holiday"
}
```

> Unavailability dates **override** weekly slots. If you're normally open Monday but mark June 15 (a Monday) as unavailable, no appointments can be booked for that day.

### How Scheduling Works (End-to-End)

1. Provider sets weekly slots (e.g., Mon-Fri 8:00-18:00, max 5 concurrent)
2. Provider marks specific dates as unavailable (holidays)
3. Driver tries to book: `POST /driver/requests/ { is_scheduled: true, scheduled_time: "..." }`
4. Backend checks:
   - Is there a slot for that day + time? 
   - Is the date marked unavailable?
   - Are there already `max_concurrent_jobs` booked at that time?
5. If valid → creates scheduled request (PENDING)
6. Request appears in provider's scheduled queue
7. Provider accepts → appointment confirmed
8. 2 hours before: both sides get a reminder notification

---

## 15. Subscriptions & Billing

Providers need an active subscription to receive jobs.

### Check Status

```
GET /api/v1/provider/subscriptions/status
```

**Response:**
```json
{
  "plan": "MONTHLY",
  "status": "ACTIVE",
  "started_at": "2026-04-15",
  "expires_at": "2026-05-15",
  "days_remaining": 3,
  "auto_renew": false
}
```

### Submit Manual Payment Proof

```
POST /api/v1/provider/subscriptions/submit-proof
```

```json
{
  "reference_number": "TXN-2026-05-15-001",
  "proof_url": "https://s3.../payment_proof.jpg"
}
```

> For providers who pay via bank transfer. Admin reviews and activates.

### Initiate Chapa Payment

```
POST /api/v1/provider/subscriptions/pay
```

```json
{
  "plan_id": 1
}
```

Returns a `checkout_url` in the `data` block. 

> **Frontend Implementation Flow for Subscriptions:**
> 1. User selects a subscription plan and clicks "Pay with Chapa".
> 2. Call the endpoint above and get the `checkout_url`.
> 3. Open this `checkout_url` in a new tab or iframe so the provider can enter their payment details on Chapa.
> 4. **Important (Webhooks):** Similar to driver payments, Chapa handles the transaction and automatically sends a secure server-to-server webhook (`POST /api/v1/webhooks/chapa`) to the backend.
> 5. The backend automatically catches this webhook, verifies the Chapa hash signature, and instantly marks the Subscription as `ACTIVE`. 
> 6. Your frontend can poll the `/api/v1/provider/subscriptions/status` endpoint every few seconds after launching the WebView to detect when it changes to `ACTIVE` to show a success screen.

---

## 16. Reviews

### List Reviews

```
GET /api/v1/provider/reviews/
```

### Reply to Review

```
POST /api/v1/provider/reviews/{id}/reply
```

```json
{
  "reply": "Thank you for your feedback! We're glad you were satisfied."
}
```

> Replies are public — drivers see them.

### Resolve Review

```
POST /api/v1/provider/reviews/{id}/resolve
```

Marks a negative review as addressed/resolved. This is internal tracking — doesn't change the review content.

---

## 17. Analytics

### Revenue Breakdown

```
GET /api/v1/provider/analytics/revenue?days=30
```

Returns revenue by day, week, or month for charting.

### Top Selling Parts

```
GET /api/v1/provider/analytics/top-parts?limit=10
```

### Technician Performance

```
GET /api/v1/provider/analytics/technicians
```

Returns per-technician metrics: jobs completed, avg rating, avg completion time.

---

## 18. Notifications

### List

```
GET /api/v1/provider/notifications/
```

### Mark Read

```
PATCH /api/v1/provider/notifications/{id}/read
PATCH /api/v1/provider/notifications/read-all
```

### Push Notification Types

| Type | Event | Action |
|------|-------|--------|
| `REQUEST` | New job request nearby | Navigate to job queue |
| `QUOTE` | Driver responded to quote | Navigate to quote detail |
| `PAYMENT` | Payment received | Show payment confirmation |
| `REVIEW` | New review posted | Navigate to reviews |
| `SUBSCRIPTION` | Subscription expiring/expired | Navigate to subscription page |
| `SYSTEM` | Platform announcement | Show notification center |
| `REMINDER` | Appointment in 2 hours | Show upcoming scheduled jobs |

---

## 19. Support & Disputes

### Threads

```
GET  /api/v1/provider/support/threads
POST /api/v1/provider/support/threads
```

```json
{
  "subject": "Payment not reflecting",
  "thread_type": "SUPPORT",
  "initial_message": "I paid yesterday but subscription shows EXPIRED."
}
```

Thread types: `SUPPORT`, `DISPUTE`

### Messages

```
GET  /api/v1/provider/support/threads/{id}/messages
POST /api/v1/provider/support/threads/{id}/messages
```

### Resolve Thread

```
POST /api/v1/provider/support/threads/{id}/resolve
```

---

## 20. File Uploads

### Presigned URL

```
POST /api/v1/provider/utils/upload-url
```

```json
{
  "file_name": "license.pdf",
  "content_type": "application/pdf"
}
```

**Response:**
```json
{
  "upload_url": "https://s3.amazonaws.com/...",
  "file_url": "https://roadhero-bucket.s3.amazonaws.com/uploads/license.pdf"
}
```

**Flow:** Get URL → PUT file to `upload_url` → Use `file_url` in API calls.

### Direct Upload

```
POST /api/v1/provider/utils/upload
Content-Type: multipart/form-data
```

---

## 21. State Machine Reference

### ServiceRequest Status (Provider Perspective)

| Status | Provider Action | What Happens Next |
|--------|----------------|-------------------|
| PENDING | Accept or Reject | ACCEPTED or REJECTED |
| ACCEPTED | Dispatch technician (set EN_ROUTE) | EN_ROUTE |
| EN_ROUTE | Technician arrives (set ARRIVED) | ARRIVED |
| ARRIVED | Start diagnosis (set DIAGNOSING) | DIAGNOSING |
| DIAGNOSING | Create + submit quote | QUOTE_PENDING |
| QUOTE_PENDING | Wait for driver | QUOTE_ACCEPTED or CANCELLED |
| QUOTE_ACCEPTED | Start work (set IN_PROGRESS) | IN_PROGRESS |
| IN_PROGRESS | Finalize job | COMPLETED |

### Quote Status

| Status | Description | Who Triggers |
|--------|-------------|--------------|
| DRAFT | Being built, items being added | Provider (auto on create) |
| SENT | Submitted to driver | Provider (submit) |
| APPROVED | Driver accepted | Driver |
| REJECTED | Driver declined | Driver |
| REVISED | Provider updated after rejection | Provider |
| EXPIRED | `valid_until` passed | System (automatic) |
| FINALIZED | Job completed with this quote | System (on finalize) |

### Technician Status

| Status | Meaning |
|--------|---------|
| AVAILABLE | Ready for new job |
| EN_ROUTE | Driving to job |
| ON_JOB | Working |
| BREAK | On break |
| OFF_DUTY | Shift ended |

---

## 22. Cross-Role Coordination

### Complete Job Lifecycle (All Three Systems)

```
Step  Driver App                Provider Web App           Technician App
────  ──────────────────────    ────────────────────────   ──────────────────
 1    Creates request       →
 2                               Push: New job!
 3                               Accepts + assigns tech  →
 4                                                          Push: New job
 5    Push: "Accepted!"                                     Sees in queue
 6                                                          Sets EN_ROUTE
 7    Map: tracking             Sees EN_ROUTE
 8                                                          Sets ARRIVED
 9    "Tech arrived"            Sees ARRIVED
10                               Creates quote
11                               Adds line items
12                               Submits quote
13    Push: "Quote ready"       Status: QUOTE_PENDING
14    Reviews quote
15    Approves              →   Push: "Quote approved"
16                                                          Sets IN_PROGRESS
17    "Work in progress"        Sees IN_PROGRESS
18                                                          Completes work
19                               Finalizes job
20    Push: "Job complete"      Revenue recorded
21    Pays (Chapa/Cash)
22    Leaves review          →  Sees review
```

### Real-Time Sync Expectations

| Event | Driver sees... | Provider sees... | Technician sees... |
|-------|---------------|-----------------|-------------------|
| Job created | "Searching..." | New pending job | — |
| Job accepted | ETA, provider info | Active job | Assigned job |
| Status → EN_ROUTE | Live map tracking | Status update | — |
| Status → ARRIVED | "Arrived" indicator | Status update | — |
| Quote submitted | Quote review screen | "Awaiting response" | — |
| Quote approved | "Work authorized" | "Approved, proceed" | Can start work |
| Job finalized | Pay + review CTAs | Revenue entry | Job in history |

> **Frontend:** Use push notifications for critical state changes. Poll job detail every 15-30s for active jobs as a fallback.

---

## 23. Error Handling

### Common Error Codes

| Error Code | HTTP | Meaning | Frontend Action |
|-----------|------|---------|-----------------|
| `UNAUTHORIZED` | 401 | Invalid/expired token | Refresh token or re-login |
| `NOT_PROVIDER` | 401 | Account is not a provider | Show error, redirect to login |
| `VALIDATION_ERROR` | 400 | Invalid input | Show field-level errors |
| `SUBSCRIPTION_EXPIRED` | 403 | Cannot accept jobs | Redirect to subscription |
| `INSUFFICIENT_STOCK` | 400 | Not enough inventory | Show stock warning |
| `INVALID_TRANSITION` | 400 | Invalid status change | Refresh job data |
| `JOB_ALREADY_ACCEPTED` | 409 | Another provider accepted first | Remove from queue |
| `NOT_FOUND` | 404 | Resource doesn't exist | Navigate back |

### Token Refresh Pattern (React)

```javascript
// Axios interceptor
api.interceptors.response.use(
  response => response,
  async error => {
    if (error.response?.status === 401 && !error.config._retry) {
      error.config._retry = true;
      const newToken = await refreshAccessToken();
      if (newToken) {
        error.config.headers.Authorization = `Bearer ${newToken}`;
        return api(error.config);
      }
      logout();
    }
    return Promise.reject(error);
  }
);
```

---

## 24. Entity Relationships

```
Provider (User, role=SERVICE_PROVIDER)
  ├── ProviderProfile (1:1) — business info, location, subscription, verification
  ├── Technicians (1:many) — staff members
  │     └── User (1:1, role=TECHNICIAN) — login account
  ├── ProviderServices (1:many) — service catalog
  ├── SpareParts (via inventory, 1:many)
  ├── ProviderAvailability (1:many) — weekly schedule slots
  ├── ProviderUnavailability (1:many) — closure dates
  ├── RevenueTransactions (1:many) — income journal
  ├── ServiceRequests (as provider, 1:many) — jobs
  │     ├── ChatMessages (1:many) — in-job messages
  │     ├── ServiceQuotes (1:many, usually 1)
  │     │     └── ServiceQuoteItems (1:many) — line items
  │     └── DriverPayment (1:1) — payment record
  ├── Reviews (received, 1:many)
  ├── SupportThreads (initiated/participating, many)
  └── Notifications (1:many)
```

---

## 25. Permissions Matrix

| Endpoint Group | Provider | Technician | Driver | Admin |
|---------------|----------|------------|--------|-------|
| Auth / Onboarding | ✅ | — | — | — |
| Dashboard | ✅ | — | — | — |
| Profile / Settings | ✅ | — | — | — |
| Service Catalog | ✅ | — | — | — |
| Technicians | ✅ (CRUD) | — | — | — |
| Inventory | ✅ | — | — | — |
| Jobs | ✅ (accept/reject/finalize) | Status updates only | Create/cancel | Monitor |
| Quotes | ✅ (create/submit) | — | Approve/reject | — |
| Revenue | ✅ | — | — | — |
| Availability | ✅ | — | — | — |
| Subscriptions | ✅ | — | — | — |
| Reviews | ✅ (reply/resolve) | — | Create | — |
| Analytics | ✅ | — | — | Platform-wide |
| Notifications | ✅ | ✅ (own) | ✅ (own) | ✅ |
| Support | ✅ | — | ✅ | ✅ |

---

## 26. Frontend Architecture Recommendations

### Recommended Stack (React)

```
src/
├── api/
│   ├── client.ts           // Axios instance + interceptors
│   ├── auth.ts             // Auth endpoints
│   ├── jobs.ts             // Job CRUD
│   ├── quotes.ts           // Quote operations
│   ├── inventory.ts        // Inventory CRUD
│   ├── technicians.ts      // Technician CRUD
│   └── ...
├── hooks/
│   ├── useAuth.ts          // Auth state + token management
│   ├── useJobs.ts          // Job polling + mutations
│   └── ...
├── pages/
│   ├── Login.tsx
│   ├── Onboarding/
│   ├── Dashboard.tsx
│   ├── Jobs/
│   │   ├── JobQueue.tsx    // Tabbed: Pending | Active | Scheduled | History
│   │   └── JobDetail.tsx   // Status updates, quote, messages
│   ├── Quotes/
│   ├── Inventory/
│   ├── Technicians/
│   ├── Revenue/
│   ├── Analytics/
│   └── Settings/
├── components/
│   ├── Layout/
│   ├── StatusBadge.tsx
│   ├── QuoteBuilder.tsx    // Interactive quote line item editor
│   └── ...
└── utils/
    ├── formatters.ts       // ETB currency, dates
    └── constants.ts        // Status enums, colors
```

### Key Patterns

1. **Poll active jobs** — Every 15-30s refresh the job queue for status changes
2. **Optimistic updates** — Show status change immediately, revert on API error
3. **Sound alerts** — Play a sound + browser notification on new pending job
4. **Real-time job count badge** — Show unread/pending count in sidebar
5. **Route guards** — Check `account_status` on every route, redirect if not ACTIVE/TRIAL
6. **Auto-refresh dashboard** — Refresh metrics on tab focus
7. **Cache meta data** — Service categories, makes/models rarely change

### UI/UX Expectations

| Screen | Behavior |
|--------|----------|
| Job Queue | Auto-refresh. Sound alert for new pending jobs. Tabs for status filters. |
| Job Detail | Real-time status. Quick-action buttons for status transitions. |
| Quote Builder | Dynamic line item table. Auto-calculate totals. Submit with confirmation. |
| Inventory | Search bar. Low-stock warnings. Inline quantity edit. |
| Revenue | Date range picker. Chart + table view. Export button. |
| Dashboard | KPI cards. Activity feed. Quick links to pending items. |

---

## 27. Common Mistakes

| Mistake | Correct Approach |
|---------|-----------------|
| Not checking `account_status` after login | Route based on status (onboarding, pending, expired, active) |
| Accepting a job without checking subscription | Backend rejects; show subscription renewal prompt |
| Not assigning technician on accept | Can assign later, but ETA matters for driver experience |
| Submitting empty quote | Add at least one line item before submitting |
| Not handling `JOB_ALREADY_ACCEPTED` (409) | Another provider grabbed it. Remove from queue gracefully. |
| Polling too infrequently | 15-30s for active jobs; longer for history |
| Not sending `device_token` on login | Push notifications won't work |
| Ignoring `expires_at` on quotes | Show expiry countdown to driver |
| Not refreshing after deducting stock | Refresh inventory list to show updated quantities |
| Building analytics from raw transactions | Use dedicated analytics endpoints instead |

---

## 28. Implementation Roadmap

### Phase 1: Auth & Setup
1. Login / Registration
2. Onboarding wizard (4 steps)
3. Token management (refresh interceptor)
4. Account status routing

### Phase 2: Core Operations
5. Dashboard metrics
6. Job queue (list with status tabs)
7. Job detail (accept/reject)
8. Job status updates
9. Job finalization

### Phase 3: Quoting
10. Quote creation
11. Line item editor (add/remove)
12. Quote submission
13. Quote status tracking

### Phase 4: Business Management
14. Service catalog (CRUD)
15. Technician management (CRUD)
16. Inventory management (CRUD + deduct)

### Phase 5: Financial
17. Revenue journal (list + walk-in logging)
18. Revenue export (CSV)
19. Subscription management
20. Analytics dashboards

### Phase 6: Scheduling
21. Weekly availability setup
22. Unavailability dates
23. Scheduled job queue

### Phase 7: Communication
24. In-job messaging
25. Push notifications (FCM)
26. Notification center
27. Reviews (list + reply)

### Phase 8: Polish
28. Support threads
29. File uploads
30. Profile settings
31. Password change

---

*End of Provider Web App Integration Guide*
