# 🧪 RoadHero — Complete Manual QA Execution Guide

> **Version:** 1.0 — Generated 2026-05-15
> **Base URL:** `https://roadhero.online`
> **Admin Panel:** `https://roadhero.online/admin/`
> **API Docs:** `https://roadhero.online/api/docs/`

---

## Table of Contents

1. [Platform Overview](#1-platform-overview)
2. [User Role Overview](#2-user-role-overview)
3. [Pre-Test Setup](#3-pre-test-setup)
4. [🚨 Workflow 1 — Emergency Roadside Assistance](#4-workflow-1--emergency-roadside-assistance)
5. [📅 Workflow 2 — Appointment + Quote Management](#5-workflow-2--appointment--quote-management)
6. [💳 Payment Testing](#6-payment-testing)
7. [⭐ Review & Rating Testing](#7-review--rating-testing)
8. [🔔 Notification Testing](#8-notification-testing)
9. [🛡️ Admin Oversight Testing](#9-admin-oversight-testing)
10. [🔄 Cross-Role Synchronization Validation](#10-cross-role-synchronization-validation)
11. [📊 Status Lifecycle Validation](#11-status-lifecycle-validation)
12. [⚠️ Issue Detection Guide](#12-issue-detection-guide)
13. [✅ Production Readiness Checklist](#13-production-readiness-checklist)

---

## 1. Platform Overview

RoadHero is a marketplace connecting **drivers** who need roadside assistance with **service providers** (garages) and their **technicians**. It supports two primary workflows:

| Workflow | Trigger | Provider Selection | Timeline |
|----------|---------|-------------------|----------|
| **Emergency** | Driver stranded | Broadcast to all nearby verified providers | Immediate (10-15 min radius) |
| **Scheduled** | Driver books ahead | Driver picks specific provider | ≥ 2 hours in future |

### Core State Machine

```
PENDING → ACCEPTED → EN_ROUTE → ARRIVED → DIAGNOSING → QUOTE_PENDING
    ↓                                                        ↓
CANCELLED                                              QUOTE_ACCEPTED → IN_PROGRESS → COMPLETED
    ↓
REJECTED
```

**Terminal states:** COMPLETED, CANCELLED, REJECTED

### Dual State Machine (V2)

| Field | Purpose | Values |
|-------|---------|--------|
| `request_stage` | Business lifecycle | BROADCAST → ASSIGNED → IN_PROGRESS → AWAITING_PAYMENT → COMPLETED / CANCELLED / DISPUTED |
| `job_status` | Technician physical status | EN_ROUTE → ARRIVED → DIAGNOSING → REPAIRING → DONE |

---

## 2. User Role Overview

| Role | Registration | Auth Method | Key Capabilities |
|------|-------------|-------------|------------------|
| **Driver** | `/api/v1/driver/auth/register` | Phone + OTP → JWT | Create requests, approve quotes, pay, review |
| **Provider** | `/api/v1/provider/auth/register` | Phone + OTP → JWT | Accept jobs, manage techs, create quotes, manage inventory |
| **Technician** | Created by provider | PIN login via `/api/v1/provider/auth/tech/login` | Update job status, view assigned jobs |
| **Admin** | Django Admin panel | Username + password | Full oversight, user verification, dispute resolution |

### Permission Boundaries (MUST enforce)

| Action | Driver | Provider | Technician | Admin |
|--------|--------|----------|------------|-------|
| Create request | ✅ | ❌ 403 | ❌ 403 | ❌ |
| Accept/reject job | ❌ 403 | ✅ | ❌ | ❌ |
| Update job status | ❌ | ✅ | ✅ (own jobs) | ❌ |
| Create quote | ❌ | ✅ | ❌ | ❌ |
| Approve/reject quote | ✅ (own request) | ❌ | ❌ | ❌ |
| Pay | ✅ | ❌ | ❌ | ❌ |
| Leave review | ✅ (completed only) | ❌ | ❌ | ❌ |
| Reply to review | ❌ | ✅ (own reviews) | ❌ | ❌ |
| Manage inventory | ❌ | ✅ | ❌ | ❌ |
| View all users | ❌ | ❌ | ❌ | ✅ |

---

## 3. Pre-Test Setup

### 3.1 Test Accounts Required

| Account | How to Create | Purpose |
|---------|--------------|---------|
| Driver | `POST /api/v1/driver/auth/register` | Emergency + scheduled requests |
| Provider | `POST /api/v1/provider/auth/register` | Accept jobs, manage business |
| Technician | `POST /api/v1/provider/technicians/` | Field work, status updates |
| Superadmin | Already exists: `+251900000000` | Admin panel access |

### 3.2 Required Seed Data (already applied)

- [x] 33 car makes, 283 vehicle models
- [x] 26 service categories (Towing, Battery, Engine Repair, etc.)
- [x] 20 spare part categories
- [x] 5 subscription plans

### 3.3 Provider Must Be Verified

The provider's `verification_status` must be `APPROVED` for most endpoints to work.

**Via Admin Panel:** Go to `https://roadhero.online/admin/` → Users → Find provider → Provider Profile → Set `verification_status` to APPROVED → Save.

**Via Django Shell:**
```python
from apps.users.models import ProviderProfile
pp = ProviderProfile.objects.get(user_id=<PROVIDER_ID>)
pp.verification_status = "APPROVED"
pp.save()
```

### 3.4 Provider Must Have Location Set

For geo-broadcast to work, the provider needs a PostGIS location:
```python
from django.contrib.gis.geos import Point
pp.location = Point(38.7636, 9.0054, srid=4326)  # lng, lat (Addis Ababa)
pp.save()
```

---

## 4. Workflow 1 — Emergency Roadside Assistance

> This is the **primary revenue-generating flow**. A driver is stranded, needs help NOW.

### Phase 1: Driver Registration & Vehicle Setup

#### Step 1.1 — Register Driver

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/auth/register` with `{"phone_number": "+2519XXXXXXXX", "password": "SecurePass123!"}` |
| **Backend Behavior** | Creates User (role=DRIVER), generates 6-digit OTP, sends SMS |
| **Expected Response** | `201` with `{"success": true, "data": {"user_id": N, "debug_code": "XXXXXX"}}` |
| **Status Changes** | User.is_verified = false |
| **Notifications** | SMS with OTP code sent to phone |
| **Validation** | ✅ Check user exists in admin panel. ✅ OTP returned in `debug_code` (test mode only). ⚠️ `debug_code` must be removed before production launch. |

#### Step 1.2 — Verify OTP

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/auth/verify-otp` with `{"phone_number": "...", "otp": "XXXXXX"}` |
| **Backend Behavior** | Validates OTP, marks user verified, returns JWT access + refresh tokens |
| **Expected Response** | `200` with `access` and `refresh` tokens |
| **Status Changes** | User.is_verified = true |
| **Validation** | ✅ Token works for authenticated requests. ✅ User shows as verified in admin. |

#### Step 1.3 — Add Vehicle

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/vehicles/` with `{"make_id": 1, "model_id": 3, "year": 2020, "plate_number": "AA-3-12345"}` |
| **Backend Behavior** | Creates Vehicle record linked to driver |
| **Expected Response** | `201` with vehicle data including `id` |
| **Validation** | ✅ `GET /api/v1/driver/vehicles/` returns the vehicle. ✅ Vehicle visible in admin panel. |

---

### Phase 2: Emergency Request Creation & Broadcast

#### Step 2.1 — Create Emergency Request

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/requests/` with body below |
| **Backend Behavior** | Creates ServiceRequest (status=PENDING, request_stage=BROADCAST), triggers Celery task `broadcast_job` |
| **Expected Response** | `201` with `request_id`, `status: PENDING`, `broadcast_radius_km`, `broadcast_expires_at` |
| **Status Changes** | ServiceRequest: status=PENDING, request_stage=BROADCAST |
| **Notifications** | Push notification to all nearby verified+online providers: "New Job Request!" |
| **Validation** | ✅ Request visible in `GET /api/v1/driver/requests/?status_group=active`. ✅ Check admin panel → Service Requests. |

**Request Body:**
```json
{
  "service_type_id": 1,
  "vehicle_id": 5,
  "description": "Engine overheating on Bole Road. Smoke from hood.",
  "location": {
    "lat": 9.0054,
    "lng": 38.7636,
    "address": "Bole Road near Edna Mall, Addis Ababa"
  },
  "is_scheduled": false
}
```

**Business Rules to Test:**
- ❌ Cannot create if driver already has an active request → `400 ACTIVE_REQUEST_EXISTS`
- ❌ Vehicle must belong to authenticated driver → `400 VALIDATION_ERROR`
- ❌ service_type_id must be valid → `400`

#### Step 2.2 — Backend: Broadcast to Providers

| Item | Detail |
|------|--------|
| **What Happens** | `BroadcastService.find_and_notify_providers()` runs via Celery |
| **Criteria** | Provider must be: APPROVED, ACTIVE/TRIAL subscription, is_online=true, location within 10km, service_categories match |
| **Creates** | `JobBroadcastOffer` records (one per matching provider, max 5) |
| **Notifications** | Each matching provider gets: type=REQUEST, "A driver needs {category} nearby. Tap to accept." |
| **If No Providers** | After broadcast_expires_at (15 min), `expand_broadcast` runs with doubled radius (up to 50km) |
| **Validation** | ✅ Check admin → Broadcast Offers tab. ✅ `offers_created` count logged. |

---

### Phase 3: Provider Accepts Job

#### Step 3.1 — Provider Sees Incoming Request

| Item | Detail |
|------|--------|
| **User Action (Provider)** | `GET /api/v1/provider/jobs/` → lists pending jobs in queue |
| **Expected UI** | New pending job card with driver name, vehicle info, category, distance, location |
| **Sound Alert** | Frontend should play audio notification on new pending job |
| **Validation** | ✅ Job appears in list. ✅ Contains: driver info, vehicle make/model, service category, location. |

#### Step 3.2 — Accept Job

| Item | Detail |
|------|--------|
| **User Action (Provider)** | `POST /api/v1/provider/jobs/{id}/accept` with `{"technician_id": 3, "eta_minutes": 15}` |
| **Backend Behavior** | `JobService.accept_job()` → transitions PENDING→ACCEPTED, sets provider & technician, creates AuditLog |
| **Expected Response** | `200` with updated job data |
| **Status Changes** | status: PENDING → ACCEPTED, request_stage: BROADCAST → ASSIGNED |
| **timestamps** | `accepted_at` set |
| **Notifications** | Driver gets push: type=REQUEST, "Provider accepted! ETA: 15 min" |
| **Validation** | ✅ Driver sees ACCEPTED status in request detail. ✅ Technician appears in provider's tech list. ✅ BroadcastOffer for this provider → response=ACCEPTED. |

**Business Rules to Test:**
- ❌ Cannot accept if job already accepted by another provider → `409 JOB_ALREADY_ACCEPTED`
- ❌ Cannot accept expired broadcast → `400`
- ❌ Non-provider role → `403`

#### Step 3.3 — Reject Job (Alternative Path)

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/provider/jobs/{id}/reject` with `{"reason": "No technicians available"}` |
| **Backend Behavior** | `JobService.reject_job()` → marks BroadcastOffer as REJECTED |
| **Status Changes** | Job remains PENDING (available for other providers). BroadcastOffer.response=REJECTED |
| **Validation** | ✅ Job still appears in other providers' queues. ✅ Rejecting provider no longer sees it. |

---

### Phase 4: Technician En Route & Job Progress

#### Step 4.1 — Dispatch Technician (EN_ROUTE)

| Item | Detail |
|------|--------|
| **User Action (Provider/Tech)** | `PATCH /api/v1/provider/jobs/{id}/status` with `{"status": "EN_ROUTE"}` |
| **Backend Behavior** | `JobService.update_status()` → transitions ACCEPTED→EN_ROUTE |
| **Status Changes** | status: ACCEPTED→EN_ROUTE, request_stage: IN_PROGRESS, job_status: EN_ROUTE |
| **Timestamps** | `technician_dispatched_at` set |
| **Notifications** | Driver push: type=JOB_UPDATE, "Technician is on the way!" |
| **Driver App** | Should start polling `GET /api/v1/driver/requests/{id}/tracking` every 10-15s |
| **Validation** | ✅ Driver sees live tracking data. ✅ Technician.current_status → EN_ROUTE. |

#### Step 4.2 — Arrived at Location

| Item | Detail |
|------|--------|
| **User Action** | `PATCH /api/v1/provider/jobs/{id}/status` with `{"status": "ARRIVED"}` |
| **Status Changes** | status: EN_ROUTE→ARRIVED, job_status: ARRIVED |
| **Timestamps** | `arrived_at` set |
| **Notifications** | Driver push: "Technician has arrived at your location" |
| **Driver App** | Stop polling tracking. Show "On Site" indicator. |
| **Validation** | ✅ `arrived_at` timestamp populated. ✅ Technician.current_status → ON_JOB. |

#### Step 4.3 — Begin Diagnosis

| Item | Detail |
|------|--------|
| **User Action** | `PATCH /api/v1/provider/jobs/{id}/status` with `{"status": "DIAGNOSING"}` |
| **Status Changes** | status: ARRIVED→DIAGNOSING, job_status: DIAGNOSING |
| **Notifications** | Driver push: "Vehicle inspection in progress" |
| **Validation** | ✅ Status correctly shows DIAGNOSING in all dashboards. |

#### Step 4.4 — In-Job Chat (During Active Statuses)

| Item | Detail |
|------|--------|
| **Provider** | `POST /api/v1/provider/jobs/{id}/messages` with `{"content": "Found the issue. Alternator belt is cracked."}` |
| **Driver** | `GET /api/v1/driver/requests/{id}/messages` → sees message |
| **Driver Reply** | `POST /api/v1/driver/requests/{id}/messages` with `{"content": "Ok, please proceed"}` |
| **Rules** | Only available during ACCEPTED through IN_PROGRESS statuses. Empty messages rejected. |
| **Notifications** | Recipient gets push: type=CHAT |
| **Validation** | ✅ Messages visible from both sides. ✅ Cannot send after COMPLETED. |

---

### Phase 5: Quote Creation & Approval

#### Step 5.1 — Create Quote

| Item | Detail |
|------|--------|
| **User Action (Provider)** | `POST /api/v1/provider/jobs/{id}/quotes` with `{"notes": "Alternator needs replacement"}` |
| **Backend Behavior** | Creates ServiceQuote (status=DRAFT), linked to job |
| **Expected Response** | `201` with quote `id`, `status: DRAFT` |
| **Validation** | ✅ Quote ID returned. ✅ Quote visible in admin. |

#### Step 5.2 — Add Line Items

| Item | Detail |
|------|--------|
| **PART item** | `POST /api/v1/provider/quotes/{qid}/items` with `{"item_type": "PART", "description": "Alternator Belt", "quantity": 1, "unit_price": 850.00, "spare_part_id": 15}` |
| **LABOR item** | Same URL with `{"item_type": "LABOR", "description": "Replacement labor (2hrs)", "quantity": 2, "unit_price": 500.00}` |
| **FEE item** | `{"item_type": "FEE", "description": "Emergency surcharge", "quantity": 1, "unit_price": 200.00}` |
| **Backend** | `ServiceQuoteItem` created, `line_total` = quantity × unit_price auto-calculated on save |
| **Validation** | ✅ Each item has correct `line_total`. ✅ `GET /api/v1/provider/quotes/{qid}/items` returns all items. |

#### Step 5.3 — Submit Quote to Driver

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/provider/quotes/{qid}/submit` |
| **Backend** | Quote status: DRAFT→SENT, auto-calculates totals via `recalculate_total()`, calculates `transparency_score`, ServiceRequest status: DIAGNOSING→QUOTE_PENDING |
| **Notifications** | Driver push: type=QUOTE, "New quote ready for your request" |
| **Validation** | ✅ Quote shows `total_amount` = labor + parts + fees - discount. ✅ `transparency_score` calculated (0-100). ✅ Request status is QUOTE_PENDING. |

#### Step 5.4 — Driver Reviews Quote

| Item | Detail |
|------|--------|
| **User Action (Driver)** | `GET /api/v1/driver/requests/{id}` → response includes embedded quote with all items, totals |
| **Expected Data** | `quote.status: SENT`, `quote.total_amount`, `quote.total_labor`, `quote.total_parts`, `quote.items[]`, `quote.transparency_score` |
| **Driver UI** | Show itemized breakdown, total, transparency score badge |
| **Validation** | ✅ All line items visible. ✅ Totals match sum of items. ✅ Score displayed. |

#### Step 5.5a — Driver Approves Quote

| Item | Detail |
|------|--------|
| **User Action (Driver)** | `POST /api/v1/provider/quotes/{qid}/approve` using **driver's token** |
| **Backend** | Quote: SENT→APPROVED, Request: QUOTE_PENDING→QUOTE_ACCEPTED, request_stage: AWAITING_PAYMENT. Creates `DriverPayment` (status=HOLD) via `PaymentService.create_payment_hold()`. If Chapa: initializes checkout URL. |
| **Status Changes** | Quote: APPROVED, Request: QUOTE_ACCEPTED, request_stage: AWAITING_PAYMENT |
| **Notifications** | Provider push: type=QUOTE, "Quote approved — proceed with work" |
| **Validation** | ✅ DriverPayment record created in admin. ✅ Commission calculated. ✅ If Chapa: `chapa_tx_ref` and `chapa_checkout_url` populated. |

#### Step 5.5b — Driver Rejects Quote (Alternative Path)

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/provider/quotes/{qid}/reject` with `{"reason": "Too expensive", "counter_offer": 2000.00}` |
| **Status Changes** | Quote: SENT→REJECTED. Request stays QUOTE_PENDING (allows revision). |
| **Notifications** | Provider push: "Quote rejected by driver" |
| **Counter-Offer** | `driver_counter_amount: 2000.00` stored on quote. Provider sees it. |
| **Revision Flow** | Provider can revise items → `POST /quotes/{qid}/submit` again → REVISED→SENT (version incremented, `QuoteRevision` snapshot created) |
| **Validation** | ✅ `quote.version` increments. ✅ `QuoteRevision` snapshot in admin. ✅ Driver gets new notification. |

---

### Phase 6: Work Execution & Completion

#### Step 6.1 — Begin Work (IN_PROGRESS)

| Item | Detail |
|------|--------|
| **User Action** | `PATCH /api/v1/provider/jobs/{id}/status` with `{"status": "IN_PROGRESS"}` |
| **Status Changes** | status: QUOTE_ACCEPTED→IN_PROGRESS, request_stage: IN_PROGRESS, job_status: REPAIRING |
| **Timestamps** | `job_started_at` set |
| **Notifications** | Driver push: "Work has started on your vehicle" |

#### Step 6.2 — Finalize Job

| Item | Detail |
|------|--------|
| **User Action (Provider)** | `POST /api/v1/provider/jobs/{id}/finalize` with `{"total_amount": 2050.00, "payment_method": "CASH", "notes": "Replaced alternator belt. Tested OK."}` |
| **Backend** | status: IN_PROGRESS→COMPLETED, request_stage: COMPLETED, job_status: DONE. Creates `RevenueTransaction` (type=APP). |
| **Timestamps** | `completed_at`, `finalized_at` set |
| **Notifications** | Driver push: type=PAYMENT, "Job complete! Rate your experience." |
| **Validation** | ✅ Request shows COMPLETED. ✅ Revenue transaction created in provider's revenue journal. ✅ Technician.current_status → AVAILABLE, Technician.jobs_completed incremented. |

**Business Rules:**
- ❌ Cannot finalize if not IN_PROGRESS → `400 INVALID_TRANSITION`
- ❌ Only assigned provider can finalize → `403`

---

### Phase 7: Payment

#### Step 7.1a — Chapa Digital Payment

| Item | Detail |
|------|--------|
| **User Action (Driver)** | `POST /api/v1/driver/requests/{id}/pay/chapa` |
| **Backend** | Calls `PaymentService._init_chapa_hold()` → generates `tx_ref`, calls Chapa API `initialize_payment()`, returns `checkout_url` |
| **Response** | `{"checkout_url": "https://checkout.chapa.co/...", "tx_ref": "RH-JOB-42-abc123"}` |
| **Driver App** | Opens `checkout_url` in WebView. Driver enters card/telebirr/bank details on Chapa. |
| **Webhook** | On successful payment, Chapa sends `POST /api/v1/webhooks/chapa` with transaction data + hash signature |
| **Backend (webhook)** | `ChapaWebhookView` validates hash against `CHAPA_WEBHOOK_SECRET`, updates DriverPayment: HOLD→COMPLETED |
| **Commission** | Default: 7% for digital, 20 ETB flat for cash. Configurable via `CommissionRule` in admin. |
| **Validation** | ✅ `checkout_url` is valid. ✅ Payment status changes to COMPLETED after webhook. ✅ `commission_amount` and `provider_payout` calculated correctly. |

#### Step 7.1b — Cash Payment

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/requests/{id}/pay/manual` with `{"amount": 2050.00, "method": "CASH"}` |
| **Backend** | Creates/updates DriverPayment with method=CASH, status=COMPLETED |
| **Validation** | ✅ Payment record created. ✅ No Chapa interaction. |

#### Step 7.2 — Escrow Release (Chapa only)

| Item | Detail |
|------|--------|
| **Trigger** | Driver confirms completion or admin releases |
| **Backend** | `PaymentService.release_escrow()` → HOLD→RELEASED, `released_at` set, `AuditLog` created |
| **Validation** | ✅ `AuditLog` action=`payment.released` in admin. ✅ `provider_payout` = amount - commission. |

---

### Phase 8: Review & Completion

#### Step 8.1 — Driver Leaves Review

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/requests/{id}/reviews` with `{"rating": 5, "comment": "Excellent!", "tags": ["Fast Service", "Professional"]}` |
| **Backend** | Creates Review (1-5 stars), auto-recalculates provider's `rating_avg` and `rating_count` |
| **Notifications** | Provider push: type=REVIEW, "New review posted" |
| **Business Rules** | Only COMPLETED requests. Rating 1-5. One review per request. Cannot modify. |
| **Validation** | ✅ `GET /api/v1/provider/reviews/` shows the review. ✅ Provider's `rating_avg` updated. ✅ Cannot re-submit → 400. |

#### Step 8.2 — Provider Replies to Review

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/provider/reviews/{id}/reply` with `{"reply": "Thank you!"}` |
| **Backend** | Sets `reply_message` and `reply_at` on Review |
| **Validation** | ✅ Reply visible when driver views reviews. ✅ `reply_at` timestamp set. |

---

## 5. Workflow 2 — Appointment + Quote Management

> Driver books a scheduled service at a specific garage.

### Phase 1: Provider Discovery

#### Step 1.1 — Find Nearby Providers

| Item | Detail |
|------|--------|
| **User Action (Driver)** | `GET /api/v1/driver/providers/nearby?lat=9.0192&lng=38.7525&radius_km=10` |
| **Backend** | PostGIS distance query on `ProviderProfile.location`, filtered by APPROVED + is_online |
| **Response** | Array of providers with `distance_km`, `rating`, `services[]`, `is_verified`, `is_online` |
| **Optional Filters** | `service_type_id`, `min_rating`, `is_verified`, `search` (by name), `sort_by` (distance/rating/name) |
| **Validation** | ✅ Providers sorted by distance. ✅ Only APPROVED providers shown. ✅ Distance is accurate. |

#### Step 1.2 — View Provider Detail

| Item | Detail |
|------|--------|
| **User Action** | `GET /api/v1/driver/providers/{id}` |
| **Response** | Full profile: business name, address, services, operating hours, rating, review count, spare parts |
| **Also** | `GET /api/v1/driver/providers/{id}/spare-parts?search=brake` → shows available parts + prices |
| **Validation** | ✅ Services list matches what provider configured. ✅ Rating matches actual review average. |

---

### Phase 2: Scheduled Request Creation

#### Step 2.1 — Create Scheduled Request

| Item | Detail |
|------|--------|
| **User Action** | `POST /api/v1/driver/requests/` with `is_scheduled: true` |
| **Backend** | Validates: scheduled_time ≥ 2 hours ahead, provider has availability slot for that day/time, not on unavailability date, under `max_concurrent_jobs` cap |
| **Status** | PENDING (awaiting provider confirmation) |
| **Notifications** | Provider push: type=APPOINTMENT, "New scheduled appointment request" |
| **Validation** | ✅ Request shows `is_scheduled: true`, `scheduled_time` populated. |

```json
{
  "service_type_id": 3,
  "vehicle_id": 5,
  "description": "Regular oil change and brake inspection",
  "location": { "lat": 9.0054, "lng": 38.7636, "address": "Bole Road" },
  "is_scheduled": true,
  "scheduled_time": "2026-05-17T14:00:00+03:00",
  "provider_id": 2
}
```

**Business Rules:**
- ❌ `scheduled_time` < 2 hours ahead → `400 "Scheduled requests must be at least 2 hours in the future"`
- ❌ Provider closed on that day (ProviderUnavailability) → `400`
- ❌ No slot for that time → `400`
- ❌ Max concurrent exceeded → `400`

#### Step 2.2 — Provider Availability Setup (Prerequisite)

| Item | Detail |
|------|--------|
| **Weekly Slots** | `POST /api/v1/provider/availability/` with `{"day_of_week": 0, "open_time": "08:00", "close_time": "18:00", "max_concurrent_jobs": 5}` |
| **Closure Dates** | `POST /api/v1/provider/availability/unavailable/` with `{"date": "2026-06-15", "reason": "Holiday"}` |
| **Rule** | Unavailability dates override weekly slots |
| **Validation** | ✅ `GET /availability/` returns all slots. ✅ Booking during closed slots → 400. |

#### Step 2.3 — Provider Accepts Appointment

Same flow as emergency accept: `POST /api/v1/provider/jobs/{id}/accept`.

**Additional for Scheduled:**
| Item | Detail |
|------|--------|
| **Reminder** | System sends push notification to both driver and provider **2 hours before** scheduled_time (type=REMINDER) |
| **Reschedule** | Driver can: `PATCH /api/v1/driver/requests/{id}/reschedule` with `{"scheduled_time": "2026-05-18T10:00:00+03:00"}` — re-validates availability |

---

### Phase 3: Quote Engine Deep Testing

#### Step 3.1 — Full Quote CRUD Cycle

| Action | Endpoint | Expected |
|--------|----------|----------|
| Create quote | `POST /provider/jobs/{id}/quotes` | 201, status=DRAFT |
| Add PART item | `POST /provider/quotes/{qid}/items` | 201, line_total = qty × price |
| Add LABOR item | Same | 201 |
| Add FEE item | Same | 201 |
| Add DISCOUNT item | Same | 201 (line_total subtracted) |
| Edit item | `PATCH /provider/quotes/{qid}/items/{iid}` | 200, recalculated |
| Delete item | `DELETE /provider/quotes/{qid}/items/{iid}` | 200/204, recalculated |
| View quote | `GET /provider/quotes/{qid}` | totals = sum of items by type |
| Submit | `POST /provider/quotes/{qid}/submit` | status: DRAFT→SENT |

#### Step 3.2 — Transparency Score Verification

| Criteria | Points | How to Verify |
|----------|--------|---------------|
| Multiple line items | +30 | Add ≥2 items |
| Parts named and sourced | +20 | Add PART-type item |
| Provider has 10+ completed jobs | +20 | Check provider's historical jobs |
| No dispute history | +20 | Verify no DISPUTED requests |
| Fast response time | +10 | Calculated externally |

**Validation:** ✅ Score updates on submit. ✅ Max score = 100. ✅ New provider with 2 items + parts → score = 70.

#### Step 3.3 — Inventory Auto-Deduction on Quote Approval

| Item | Detail |
|------|--------|
| **Setup** | Add spare part to inventory: `POST /api/v1/provider/inventory/` with `{"name": "Brake Pad", "quantity": 50, "price": 400}` |
| **Quote Item** | Add line item with `spare_part_id: <part_id>`, `quantity: 2` |
| **On Quote Approval** | Inventory quantity should decrease by 2 (50 → 48) |
| **Validation** | ✅ `GET /api/v1/provider/inventory/{part_id}` → quantity = 48. ✅ If insufficient stock → approval fails with `400 INSUFFICIENT_STOCK`. |

---

## 6. Payment Testing

### 6.1 Chapa End-to-End

| Step | Action | Expected |
|------|--------|----------|
| 1 | Quote approved with Chapa method | `DriverPayment` created (status=HOLD) |
| 2 | Driver calls `/pay/chapa` | Returns `checkout_url` + `tx_ref` |
| 3 | Open checkout_url in browser | Chapa payment page loads |
| 4 | Complete test payment | Chapa calls webhook `POST /api/v1/webhooks/chapa` |
| 5 | Backend processes webhook | Payment: HOLD→COMPLETED. `chapa_response` stored. |
| 6 | Driver confirms completion | `PaymentService.release_escrow()`: COMPLETED→RELEASED |

**Commission Verification:**
```
amount = 2850.00 ETB
commission (7%) = 199.50 ETB
provider_payout = 2650.50 ETB
```

### 6.2 Cash Payment

| Step | Action | Expected |
|------|--------|----------|
| 1 | Job finalized with payment_method=CASH | RevenueTransaction created |
| 2 | Driver confirms: `/pay/manual` | Payment recorded, status=COMPLETED |
| 3 | Commission | Flat 20 ETB for cash |

### 6.3 Payment State Machine

```
PENDING → HOLD (on quote approval, Chapa)
           ↓
         RELEASED (on escrow release)
           ↓
         COMPLETED (final)

PENDING → COMPLETED (cash, immediate)

Any holdable state → REFUNDED (on dispute/cancellation)
Any state → FAILED (Chapa API error)
```

### 6.4 Refund Testing

| Item | Detail |
|------|--------|
| **Trigger** | Admin or system initiates refund |
| **Backend** | `PaymentService.process_refund()` → status=REFUNDED, `refunded_at` set, AuditLog created |
| **Validation** | ✅ AuditLog action=`payment.refunded`. ✅ Amount matches original. |

---

## 7. Review & Rating Testing

| Test Case | Action | Expected |
|-----------|--------|----------|
| Submit review | `POST /driver/requests/{id}/reviews` | 201, provider rating recalculated |
| Duplicate review | Same endpoint again | 400 (OneToOne constraint) |
| Review non-completed | Request in IN_PROGRESS | 400 "Can only review completed" |
| Rating out of range | rating: 0 or 6 | 400 validation error |
| Provider reply | `POST /provider/reviews/{id}/reply` | 200, reply_message set |
| Provider resolve | `POST /provider/reviews/{id}/resolve` | 200, is_resolved=true |
| Cross-role check | Provider tries to review | 403 |

**Rating Cache Verification:**
After review, check `ProviderProfile.rating_avg` equals `AVG(all reviews for this provider)`.

---

## 8. Notification Testing

### 8.1 Notification Types & Triggers

| Type | Trigger | Recipient | Contains |
|------|---------|-----------|----------|
| REQUEST | New broadcast offer | Provider | "New job request nearby" |
| REQUEST | Job accepted | Driver | "Provider accepted! ETA: X min" |
| JOB_UPDATE | Status change (EN_ROUTE, ARRIVED, etc.) | Driver | Status-specific message |
| QUOTE | Quote submitted | Driver | "New quote ready" |
| QUOTE | Quote approved/rejected | Provider | "Quote approved/rejected" |
| PAYMENT | Payment confirmed | Both | "Payment confirmed" |
| REVIEW | New review | Provider | "New review posted" |
| CHAT | New message | Other party | "New message" |
| REMINDER | 2hrs before appointment | Both | "Upcoming appointment" |
| SUBSCRIPTION | Subscription expiring | Provider | "Subscription expiring in X days" |
| VERIFICATION | Account verified/rejected | Provider | "Verification status updated" |

### 8.2 Notification CRUD

| Action | Endpoint | Expected |
|--------|----------|----------|
| List | `GET /notifications/` | Paginated, newest first |
| Mark read | `PATCH /notifications/{id}/read` | is_read → true |
| Mark all read | `PATCH /notifications/read-all` | All → is_read=true |
| Deep link | Check `related_object_id` + `related_object_type` | Points to correct resource |

### 8.3 Push Notifications

| Item | Detail |
|------|--------|
| **Status** | ⚠️ Firebase NOT configured — push delivery is currently disabled |
| **In-app** | Notification records ARE created correctly in DB |
| **Action Required** | Configure `FIREBASE_SERVICE_ACCOUNT` to enable push delivery |

---

## 9. Admin Oversight Testing

### 9.1 Admin Panel Navigation

| Section | URL | What to Check |
|---------|-----|---------------|
| Users | `/admin/users/user/` | All users, filter by role, search by phone |
| Service Requests | `/admin/services/servicerequest/` | All requests with status filters |
| Quotes | `/admin/provider/servicequote/` | Quote details + items |
| Payments | `/admin/services/driverpayment/` | Payment status, amounts, Chapa refs |
| Reviews | `/admin/services/review/` | Ratings, comments, replies |
| Notifications | `/admin/notifications/notification/` | Delivery status |
| Provider Profiles | `/admin/users/providerprofile/` | Verification status, subscription |
| Audit Logs | `/admin/core/auditlog/` | All system actions logged |
| Broadcast Offers | `/admin/services/jobbroadcastoffer/` | Which providers received which offers |

### 9.2 Admin Actions

| Action | How | Expected |
|--------|-----|----------|
| Verify provider | Provider Profile → verification_status=APPROVED | Provider can now accept jobs |
| Reject provider | verification_status=REJECTED | Provider gets 403 on job endpoints |
| View disputes | Support Threads → filter type=DISPUTE | See all active disputes |
| Delete user | Users → Delete action | Cascades safely (SET_NULL on FKs) |

### 9.3 Audit Trail

Every significant action creates an `AuditLog` entry:

| Action | When | Data Stored |
|--------|------|-------------|
| `job.accepted` | Provider accepts job | job_id, provider_id |
| `job.status_changed` | Any status transition | old_status → new_status |
| `payment.released` | Escrow released | amount, provider_payout, commission |
| `payment.refunded` | Refund processed | amount, reason |

---

## 10. Cross-Role Synchronization Validation

### 10.1 Status Sync Test

After each status change, verify the status is **identical** when viewed from all three perspectives:

| After Action | Driver View | Provider View | Admin View |
|-------------|-------------|---------------|------------|
| Request created | `GET /driver/requests/{id}` → PENDING | `GET /provider/jobs/` → PENDING | Admin → PENDING |
| Job accepted | → ACCEPTED | → ACCEPTED | → ACCEPTED |
| EN_ROUTE | → EN_ROUTE | → EN_ROUTE | → EN_ROUTE |
| Quote submitted | → QUOTE_PENDING | → QUOTE_PENDING | → QUOTE_PENDING |
| Quote approved | → QUOTE_ACCEPTED | → QUOTE_ACCEPTED | → QUOTE_ACCEPTED |
| Finalized | → COMPLETED | → COMPLETED | → COMPLETED |

**⚠️ Common Sync Issues:**
- `request_stage` and `status` fields may diverge if `transition_to()` not called correctly
- `job_status` should be null for PENDING/ACCEPTED states and populated for EN_ROUTE+

### 10.2 Quote Data Consistency

| Check | From Driver | From Provider | Must Match |
|-------|------------|---------------|------------|
| total_amount | In request detail response | In quote detail | ✅ Exactly equal |
| item count | In embedded quote | `GET /quotes/{qid}/items` | ✅ Same |
| transparency_score | In request detail | In quote detail | ✅ Same |

### 10.3 Notification Delivery Symmetry

For every status change, verify **both sides** received notifications:

| Event | Driver Gets | Provider Gets |
|-------|------------|---------------|
| Request created | — | REQUEST notification |
| Job accepted | REQUEST notification | — |
| EN_ROUTE | JOB_UPDATE | — |
| Quote submitted | QUOTE notification | — |
| Quote approved | — | QUOTE notification |
| Job completed | PAYMENT notification | — |
| Review posted | — | REVIEW notification |

---

## 11. Status Lifecycle Validation

### 11.1 Valid Transitions Matrix

| From | Valid → To | Who Triggers |
|------|-----------|-------------|
| PENDING | ACCEPTED, CANCELLED, REJECTED | Provider (accept/reject), Driver (cancel) |
| ACCEPTED | EN_ROUTE, CANCELLED | Provider/Tech, Driver |
| EN_ROUTE | ARRIVED, CANCELLED | Tech |
| ARRIVED | DIAGNOSING, IN_PROGRESS | Tech |
| DIAGNOSING | QUOTE_PENDING, IN_PROGRESS | Provider (submit quote), Tech (skip quote) |
| QUOTE_PENDING | QUOTE_ACCEPTED, DIAGNOSING, CANCELLED | Driver (approve), Provider (revise), Driver (cancel) |
| QUOTE_ACCEPTED | IN_PROGRESS | Tech |
| IN_PROGRESS | COMPLETED | Provider (finalize) |

### 11.2 Invalid Transition Testing

Attempt each of these — all must return `400 INVALID_TRANSITION`:

| Attempt | Expected |
|---------|----------|
| PENDING → IN_PROGRESS (skip acceptance) | 400 |
| EN_ROUTE → COMPLETED (skip work) | 400 |
| COMPLETED → IN_PROGRESS (reverse) | 400 |
| CANCELLED → ACCEPTED (revive) | 400 |
| QUOTE_PENDING → COMPLETED (skip approval) | 400 |

### 11.3 Timestamp Verification

After full lifecycle, verify ALL timestamps populated:

```
created_at         → on creation
accepted_at        → on ACCEPTED
technician_dispatched_at → on EN_ROUTE
arrived_at         → on ARRIVED
job_started_at     → on IN_PROGRESS
completed_at       → on COMPLETED
finalized_at       → on finalize
```

---

## 12. Issue Detection Guide

### 12.1 Common Breaking Points

| Issue | Symptom | Root Cause | How to Detect |
|-------|---------|------------|--------------|
| Broadcast finds 0 providers | Driver stuck in PENDING forever | Provider has no location set, or is_online=false, or not APPROVED | Check provider profile in admin |
| Quote total mismatch | Total ≠ sum of items | `recalculate_total()` not called after item changes | Compare `total_amount` with manual sum |
| Status but no notification | Driver not notified of acceptance | Firebase not configured | Check notification records in DB |
| Stale Technician status | Tech shows AVAILABLE while on a job | `current_status` not updated on assignment | Check Technician model in admin |
| Permission leak | Driver can access provider endpoints | Missing permission class on view | Test cross-role access patterns |
| Double payment | Two DriverPayment records for one request | OneToOneField should prevent this | Check DB constraints |
| Orphaned broadcast | Job accepted but offers not expired | `respond_at` not set on BroadcastOffer | Check offers in admin |

### 12.2 Signs of Backend/Frontend Mismatch

| Sign | What to Check |
|------|---------------|
| 400 "Method not allowed" | Frontend using wrong HTTP method (POST vs PATCH) |
| 400 "field required" | Frontend sending wrong field names (e.g., `start_time` vs `open_time`) |
| 403 on everything | Provider not APPROVED, or wrong role token |
| Empty responses from valid endpoints | Serializer fields not matching model fields |
| Quote amounts showing 0 | `recalculate_total()` not triggered |

### 12.3 Data Integrity Checks (Admin Panel)

| Check | SQL/Admin Query | Expected |
|-------|----------------|----------|
| Orphan payments | Payments without service_request | 0 results |
| Active + no provider | Requests in ACCEPTED+ with provider=null | 0 results |
| Completed + no timestamps | COMPLETED without completed_at | 0 results |
| Reviews for non-completed | Reviews linked to non-COMPLETED requests | 0 results |
| Negative inventory | SparePart with quantity < 0 | 0 results |

---

## 13. Production Readiness Checklist

### ✅ Already Done

- [x] HTTPS/SSL configured (`roadhero.online`)
- [x] Database migrations applied (all apps)
- [x] Seed data loaded (makes, models, categories, plans)
- [x] Superadmin created
- [x] Admin dashboard working
- [x] All API endpoints responding
- [x] Chapa payment keys configured (test mode)
- [x] Chapa webhook URL set
- [x] 101 API tests passed (0 failures)

### 🔴 Must Fix Before Launch

- [ ] **Remove `debug_code` from OTP responses** — exposes OTPs publicly
- [ ] **Configure Firebase** — push notifications are completely disabled
- [ ] **Set provider locations** — geo-broadcast will find 0 providers without PostGIS locations
- [ ] **Switch Chapa to Live keys** — currently on TEST keys (`CHASECK_TEST-...`)
- [ ] **Set `DEBUG=False`** — verify Django debug mode is off
- [ ] **Set `DJANGO_SECRET_KEY`** — replace placeholder with secure random key

### 🟡 Recommended Before Launch

- [ ] Configure real SMS gateway (currently OTPs only in debug_code)
- [ ] Set up monitoring/alerting (Sentry or similar)
- [ ] Configure database backups (automated pg_dump)
- [ ] Load test with concurrent requests (broadcast race conditions)
- [ ] Set up log rotation in Docker
- [ ] Configure CORS for specific frontend domains (currently `CORS_ALLOW_ALL_ORIGINS=True`)

### 🟢 Nice to Have

- [ ] Rate limiting on auth endpoints
- [ ] API versioning strategy for breaking changes
- [ ] Automated smoke test cron job
- [ ] Health check monitoring (Uptime Robot or similar)
