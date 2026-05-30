# RoadHero Quote Engine — Complete Integration Guide

> **Base URL:** `https://roadhero.online/api/v1`
> **Auth:** All requests require `Authorization: Bearer <token>` unless marked `[PUBLIC]`.

---

## State Machine

```mermaid
stateDiagram-v2
    direction LR
    [*] --> PENDING: Driver creates request
    PENDING --> ACCEPTED: Provider accepts
    ACCEPTED --> EN_ROUTE: Tech dispatched
    EN_ROUTE --> ARRIVED: Tech on site
    ARRIVED --> DIAGNOSING: Tech inspects
    DIAGNOSING --> QUOTE_PENDING: Quote submitted
    QUOTE_PENDING --> QUOTE_ACCEPTED: Driver approves
    QUOTE_PENDING --> DIAGNOSING: Driver rejects (revise)
    QUOTE_ACCEPTED --> IN_PROGRESS: Work begins
    IN_PROGRESS --> COMPLETED: Work done
    PENDING --> CANCELLED: Driver/Provider cancels
    PENDING --> REJECTED: Provider rejects
```

### Status Reference

| Status | Who Triggers | Description |
|--------|-------------|-------------|
| `PENDING` | Driver | Request created, awaiting provider |
| `ACCEPTED` | Provider | Provider accepted, tech assigned |
| `EN_ROUTE` | Technician | Tech is driving to location |
| `ARRIVED` | Technician | Tech is on site |
| `DIAGNOSING` | Technician | Tech inspecting vehicle |
| `QUOTE_PENDING` | System | Quote submitted, awaiting driver approval |
| `QUOTE_ACCEPTED` | Driver | Driver approved the quote |
| `IN_PROGRESS` | Technician | Repair work in progress |
| `COMPLETED` | Technician | Work finished |
| `CANCELLED` | Driver | Driver cancelled request |
| `REJECTED` | Provider | Provider declined request |

---

## Authentication (3 Roles)

### 1. Driver Login

```
POST /driver/auth/login
```

**Request:**
```json
{
  "phone_number": "+251911223344",
  "password": "SecurePass123!"
}
```

**Response (200):**
```json
{
  "success": true,
  "message": null,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh": "eyJhbGciOiJIUzI1NiIs...",
    "user": {
      "id": 99,
      "phone_number": "+251911223344",
      "full_name": "Abebe Kebede",
      "role": "DRIVER",
      "is_verified": true,
      "language": "EN"
    }
  }
}
```

> Use `data.token` as `Bearer` token for all Driver requests.

---

### 2. Provider Login

```
POST /provider/auth/login
```

**Request:**
```json
{
  "phone_number": "+251922334455",
  "password": "ProviderPass99!",
  "device_token": "fcm_token_for_push"
}
```

**Response (200):**
```json
{
  "success": true,
  "message": null,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh": "eyJhbGciOiJIUzI1NiIs...",
    "user": {
      "id": 100,
      "phone_number": "+251922334455",
      "full_name": "Haile Auto Repair",
      "role": "SERVICE_PROVIDER"
    }
  }
}
```

---

### 3. Technician Login (PIN)

```
POST /provider/auth/tech/login
```

**Request:**
```json
{
  "phone_number": "+251933445566",
  "pin": "123456"
}
```

**Response (200):**
```json
{
  "success": true,
  "message": null,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh": "eyJhbGciOiJIUzI1NiIs...",
    "user": {
      "id": 101,
      "phone_number": "+251933445566",
      "full_name": "Dawit Mengistu",
      "role": "TECHNICIAN"
    },
    "technician": {
      "id": 91,
      "provider_name": "Haile Auto Repair",
      "specialties": ["towing", "electrician"]
    }
  }
}
```

> Save `data.technician.id` — needed for job assignment.

---

## Complete Workflow

### Step 1: Driver Creates Service Request

**Role:** 🚗 Driver

```
POST /driver/requests/
Content-Type: multipart/form-data
Authorization: Bearer <driver_token>
```

**Request (form-data):**

| Key | Value | Type |
|-----|-------|------|
| `provider_id` | `100` | text |
| `vehicle_id` | `17` | text |
| `service_type_id` | `36` | text |
| `description` | `Engine making clicking noise` | text |
| `is_scheduled` | `false` | text |
| `location` | `{"lat": 9.0192, "lng": 38.7525, "address": "Bole Road"}` | text |
| `photo` | *(file)* | file (optional) |

**Response (201):**
```json
{
  "success": true,
  "message": null,
  "data": {
    "request_id": 70,
    "status": "PENDING"
  }
}
```

> Save `request_id` — this is the `job_id` used in all subsequent calls.

---

### Step 2: Provider Accepts + Assigns Technician

**Role:** 🔧 Provider

```
POST /provider/jobs/{job_id}/accept
Content-Type: application/json
Authorization: Bearer <provider_token>
```

**Request:**
```json
{
  "technician_id": 91,
  "eta_minutes": 15
}
```

**Response (200):**
```json
{
  "success": true,
  "message": "Job accepted.",
  "data": {
    "status": "ACCEPTED",
    "technician_id": 91
  }
}
```

> `technician_id` is optional. If omitted, the job is accepted without assignment.
> The driver receives a push notification: *"Your service request has been accepted. ETA: 15 minutes."*

---

### Step 3: Technician Status Transitions

**Role:** 👨‍🔧 Technician

The technician drives to the location and updates status at each stage.

```
PATCH /provider/tech/jobs/{job_id}/status
Content-Type: application/json
Authorization: Bearer <tech_token>
```

#### 3a. EN_ROUTE (leaving the garage)

**Request:**
```json
{ "status": "EN_ROUTE" }
```

**Response (200):**
```json
{
  "success": true,
  "message": "Status updated to EN_ROUTE.",
  "data": { "status": "EN_ROUTE" }
}
```

#### 3b. ARRIVED (at the driver's location)

```json
{ "status": "ARRIVED" }
```

#### 3c. DIAGNOSING (inspecting the vehicle)

```json
{ "status": "DIAGNOSING" }
```

> After DIAGNOSING, the provider/tech creates a quote with itemized costs.

---

### Step 4: Provider Creates Quote

**Role:** 🔧 Provider

```
POST /provider/jobs/{job_id}/quotes
Content-Type: application/json
Authorization: Bearer <provider_token>
```

**Request:**
```json
{
  "notes": "After diagnosis: needs oil change + new brake pads",
  "technician_id": 91
}
```

**Response (201):**
```json
{
  "success": true,
  "message": "Quote draft created.",
  "data": {
    "id": 1,
    "job": 70,
    "technician": 91,
    "provider": 100,
    "status": "DRAFT",
    "notes": "After diagnosis: needs oil change + new brake pads",
    "total_amount": "0.00",
    "items": [],
    "created_at": "2026-05-13T00:40:50+03:00",
    "updated_at": "2026-05-13T00:40:50+03:00",
    "approved_at": null,
    "rejected_at": null,
    "rejection_reason": null
  }
}
```

> Save `data.id` as the `quote_id` for subsequent calls.
> Job must be in `ARRIVED`, `DIAGNOSING`, or `IN_PROGRESS` status.

---

### Step 5: Add Line Items to Quote

**Role:** 🔧 Provider

There are **two ways** to add parts to a quote:

| Method | `spare_part` field | Auto-deduct on approval? | Use When |
|--------|-------------------|-------------------------|----------|
| **🔗 Inventory-linked** | Set to spare part ID | ✅ Yes, stock decreases automatically | Provider has the part in their inventory |
| **✏️ Manual entry** | Omit or `null` | ❌ No | Custom labor, parts not in inventory |

```
POST /provider/quotes/{quote_id}/items
Content-Type: application/json
Authorization: Bearer <provider_token>
```

#### 5a. Add PART from Inventory (🔗 auto-deduct)

First, list the provider's inventory to find part IDs:

```
GET /provider/inventory/
GET /provider/inventory/?search=oil
Authorization: Bearer <provider_token>
```

**Inventory Response:**
```json
{
  "success": true,
  "data": [
    {
      "id": 193,
      "name": "Engine Oil 5W-30 (4L)",
      "price": "1200.00",
      "quantity": 10,
      "low_stock_threshold": 2,
      "description": "Synthetic motor oil"
    },
    {
      "id": 194,
      "name": "Brake Pads Front (Toyota)",
      "price": "450.00",
      "quantity": 8,
      "low_stock_threshold": 2
    }
  ]
}
```

Now add an inventory-linked item using the `spare_part` field:

**Request:**
```json
{
  "item_type": "PART",
  "description": "Engine Oil 5W-30 (4L)",
  "quantity": 2,
  "unit_price": 1200.00,
  "spare_part": 193
}
```

**Response (201):**
```json
{
  "success": true,
  "message": "Item added to quote.",
  "data": {
    "id": 1,
    "item_type": "PART",
    "description": "Engine Oil 5W-30 (4L)",
    "quantity": 2,
    "unit_price": "1200.00",
    "line_total": "2400.00",
    "spare_part": 193
  }
}
```

> ⚠️ When the driver approves this quote, `Engine Oil` stock will auto-decrease from **10 → 8** (quantity 2 used).

#### 5b. Add another PART from inventory

```json
{
  "item_type": "PART",
  "description": "Brake Pads Front (Toyota)",
  "quantity": 1,
  "unit_price": 450.00,
  "spare_part": 194
}
```

> Stock will auto-decrease from **8 → 7** on approval.

#### 5c. Add LABOR (✏️ manual — no inventory link)

```json
{
  "item_type": "LABOR",
  "description": "Oil change + brake replacement (1.5hr)",
  "quantity": 1,
  "unit_price": 500.00
}
```

**Response (201):**
```json
{
  "success": true,
  "message": "Item added to quote.",
  "data": {
    "id": 3,
    "item_type": "LABOR",
    "description": "Oil change + brake replacement (1.5hr)",
    "quantity": 1,
    "unit_price": "500.00",
    "line_total": "500.00",
    "spare_part": null
  }
}
```

> `line_total` = `quantity × unit_price` (auto-calculated)
> `total_amount` on the quote is auto-recalculated after each item add/remove.

#### Item Types

| Type | `spare_part` | Use Case |
|------|-------------|----------|
| `PART` | Optional (inventory ID) | Spare parts, consumables — links to stock |
| `LABOR` | Always null | Service work hours, diagnostic fees |

---

### Step 6: View Full Quote

**Role:** 🔧 Provider or 🚗 Driver

```
GET /provider/quotes/{quote_id}
Authorization: Bearer <provider_token or driver_token>
```

**Response (200):**
```json
{
  "success": true,
  "message": null,
  "data": {
    "id": 1,
    "job": 70,
    "technician": 91,
    "provider": 100,
    "status": "DRAFT",
    "notes": "After diagnosis: needs oil change + new brake pads",
    "total_amount": "2850.00",
    "items": [
      {
        "id": 1,
        "item_type": "LABOR",
        "description": "Oil change labor (30 min)",
        "quantity": 1,
        "unit_price": "250.00",
        "line_total": "250.00",
        "spare_part": null
      },
      {
        "id": 2,
        "item_type": "PART",
        "description": "Synthetic Motor Oil 5W-30 (4L)",
        "quantity": 1,
        "unit_price": "1200.00",
        "line_total": "1200.00",
        "spare_part": null
      },
      {
        "id": 3,
        "item_type": "PART",
        "description": "Brake Pads (Front Pair)",
        "quantity": 2,
        "unit_price": "450.00",
        "line_total": "900.00",
        "spare_part": null
      },
      {
        "id": 4,
        "item_type": "LABOR",
        "description": "Brake pad replacement labor (1 hr)",
        "quantity": 1,
        "unit_price": "500.00",
        "line_total": "500.00",
        "spare_part": null
      }
    ],
    "approved_at": null,
    "rejected_at": null,
    "rejection_reason": null,
    "created_at": "2026-05-13T00:40:50+03:00",
    "updated_at": "2026-05-13T00:40:55+03:00"
  }
}
```

> Both provider and driver can view the same quote. Access is checked by ownership.

---

### Step 7: Remove a Line Item (Optional)

**Role:** 🔧 Provider

```
DELETE /provider/quotes/{quote_id}/items/{item_id}
Authorization: Bearer <provider_token>
```

**Response (200):**
```json
{
  "success": true,
  "message": "Item removed.",
  "data": null
}
```

> Only works on `DRAFT` or `REVISED` quotes.

---

### Step 8: Submit Quote to Driver

**Role:** 🔧 Provider

```
POST /provider/quotes/{quote_id}/submit
Authorization: Bearer <provider_token>
```

**No request body needed.**

**Response (200):**
```json
{
  "success": true,
  "message": "Quote sent to driver.",
  "data": {
    "id": 1,
    "status": "SENT",
    "total_amount": "2850.00",
    "items": [ ... ]
  }
}
```

**Side Effects:**
- Quote status: `DRAFT` → `SENT`
- Job status: `DIAGNOSING` → `QUOTE_PENDING`
- Driver receives push notification: *"You've received a service quote for 2850.00 ETB. Please review and approve."*

**Validation:** At least one item must exist — empty quotes cannot be submitted.

---

### Step 9: Driver Approves Quote

**Role:** 🚗 Driver

```
POST /provider/quotes/{quote_id}/approve
Authorization: Bearer <driver_token>
```

**No request body needed.**

**Response (200):**
```json
{
  "success": true,
  "message": "Quote approved. Work can proceed.",
  "data": {
    "id": 1,
    "status": "APPROVED",
    "total_amount": "2850.00",
    "approved_at": "2026-05-13T00:41:02.324627+03:00",
    "items": [ ... ]
  }
}
```

**Side Effects:**
- Quote status: `SENT` → `APPROVED`
- Job status: `QUOTE_PENDING` → `QUOTE_ACCEPTED`
- **Inventory auto-deduction:** Any `PART` items linked to `spare_part_id` will have their stock quantity reduced automatically.
- Provider receives push notification: *"Driver approved your quote of 2850.00 ETB. Proceed with the repair."*

**Security:** Only the driver who owns the service request can approve. Returns `403 FORBIDDEN` otherwise.

---

### Step 9b: Driver Rejects Quote (Alternative)

**Role:** 🚗 Driver

```
POST /provider/quotes/{quote_id}/reject
Authorization: Bearer <driver_token>
```

**Request:**
```json
{
  "rejection_reason": "Too expensive, will look for alternatives."
}
```

**Response (200):**
```json
{
  "success": true,
  "message": "Quote rejected.",
  "data": {
    "id": 1,
    "status": "REJECTED",
    "rejected_at": "2026-05-13T00:42:00+03:00",
    "rejection_reason": "Too expensive, will look for alternatives."
  }
}
```

> After rejection, the provider can revise and resubmit a new quote.

---

### Step 10: Technician Completes the Job

**Role:** 👨‍🔧 Technician

After the quote is approved, the technician does the repair work.

```
PATCH /provider/tech/jobs/{job_id}/status
Authorization: Bearer <tech_token>
```

#### 10a. Start Work

```json
{ "status": "IN_PROGRESS" }
```

> Transition: `QUOTE_ACCEPTED` → `IN_PROGRESS`

#### 10b. Mark Complete

```json
{ "status": "COMPLETED" }
```

> Transition: `IN_PROGRESS` → `COMPLETED`
> Driver receives push notification: *"Your technician is finished the service."*

---

### Step 11: Provider Finalizes & Records Revenue

**Role:** 🔧 Provider

```
POST /provider/jobs/{job_id}/finalize
Content-Type: application/json
Authorization: Bearer <provider_token>
```

**Request:**
```json
{
  "total_amount_collected": 2850.00,
  "payment_method": "CASH",
  "internal_notes": "All parts installed, test drive OK. Customer satisfied."
}
```

**Response (200):**
```json
{
  "success": true,
  "message": "Job finalized and revenue recorded.",
  "data": {
    "status": "COMPLETED",
    "total_collected": 2850.0
  }
}
```

**Side Effects:**
- Revenue entry created in `RevenueTransaction` table
- Driver receives push notification: *"Your service has been completed. Please leave a review!"*

**Payment Methods:** `CASH`, `TELEBIRR`, `CBE`, `CHAPA`

> **Note:** Finalize requires job status to be `IN_PROGRESS`. The technician must complete it first, then the provider finalizes.

---

## Technician Job Queue & History

### Active Job Queue

```
GET /provider/tech/jobs
Authorization: Bearer <tech_token>
```

**Query Params (optional):**

| Param | Example | Description |
|-------|---------|-------------|
| `status` | `ARRIVED,DIAGNOSING` | Comma-separated filter. Default: all active statuses |

**Response (200):**
```json
{
  "success": true,
  "data": [
    {
      "id": 70,
      "status": "ACCEPTED",
      "driver_name": "Abebe Kebede",
      "driver_phone": "+251911223344",
      "service_type": "Towing",
      "description": "Engine making clicking noise",
      "address": "Bole Road, Addis Ababa",
      "provider_name": "Haile Auto Repair",
      "created_at": "2026-05-13T00:40:45+03:00",
      "accepted_at": "2026-05-13T00:40:48+03:00"
    }
  ]
}
```

> Default filter: only shows `ACTIVE` statuses (excludes `COMPLETED`, `CANCELLED`, `REJECTED`).

---

### Job History

```
GET /provider/tech/jobs/history?days=30
Authorization: Bearer <tech_token>
```

**Response (200):**
```json
{
  "success": true,
  "data": {
    "period_days": 30,
    "total_completed": 3,
    "jobs": [
      {
        "id": 70,
        "service_type": "Towing",
        "driver_name": "Abebe Kebede",
        "description": "Engine making clicking noise",
        "total_collected": "2850.00",
        "completed_at": "2026-05-13T00:41:05+03:00"
      }
    ]
  }
}
```

---

## Driver Request List (with Garage Profile)

```
GET /driver/requests/?status_group=active
GET /driver/requests/?status_group=history
Authorization: Bearer <driver_token>
```

**Response (200):**
```json
{
  "success": true,
  "data": [
    {
      "request_id": 70,
      "status": "COMPLETED",
      "provider": {
        "id": 100,
        "full_name": "Haile Gebrselassie",
        "phone_number": "+251922334455",
        "provider_profile": {
          "business_name": "Haile Auto Repair",
          "address": "Bole Sub-city, Addis Ababa",
          "rating_avg": "4.80",
          "rating_count": 42,
          "is_online": true,
          "service_categories": [
            { "id": 1, "name": "Towing Service" },
            { "id": 2, "name": "General Repair" }
          ],
          "working_hours": { "mon": "08:00-18:00" },
          "coverage_radius_km": 15.0
        }
      },
      "service_type": { "id": 36, "name": "Towing" },
      "vehicle": {
        "id": 17,
        "make": { "id": 1, "name": "Toyota" },
        "model": { "id": 1, "name": "Corolla" },
        "year": 2022,
        "plate_number": "AA-12345"
      },
      "description": "Engine making clicking noise",
      "photo_url": "",
      "incident_address": "Bole Road, Addis Ababa",
      "is_scheduled": false,
      "scheduled_time": null,
      "created_at": "2026-05-13T00:40:45+03:00",
      "accepted_at": "2026-05-13T00:40:48+03:00",
      "completed_at": "2026-05-13T00:41:05+03:00",
      "cancelled_at": null
    }
  ]
}
```

> The `provider.provider_profile` object contains the full garage business details.

---

## Error Handling

All error responses follow this format:

```json
{
  "success": false,
  "error_code": "ERROR_CODE",
  "message": "Human-readable error message.",
  "details": null
}
```

### Common Error Codes

| Code | HTTP | When |
|------|------|------|
| `UNAUTHORIZED` | 401 | Missing or expired token |
| `FORBIDDEN` | 403 | Wrong role (e.g., provider trying to approve own quote) |
| `NOT_FOUND` | 404 | Job/quote/item doesn't exist or doesn't belong to user |
| `BAD_REQUEST` | 400 | Invalid state transition (e.g., PENDING → COMPLETED) |
| `VALIDATION_ERROR` | 400 | Missing required fields, empty quote submission |
| `PROVIDER_OFFLINE` | 400 | Provider is offline, can't create request |
| `REQUEST_ALREADY_TAKEN` | 409 | Job already accepted by another action |
| `INSUFFICIENT_STOCK` | 400 | Spare part stock too low for quote approval |

---

## Quote Status Lifecycle

```
DRAFT → SENT → APPROVED
                ↘ REJECTED → (Provider revises) → REVISED → SENT → ...
```

| Status | Description |
|--------|-------------|
| `DRAFT` | Provider is building the quote, adding items |
| `SENT` | Submitted to driver for review |
| `APPROVED` | Driver accepted — inventory deducted, work can begin |
| `REJECTED` | Driver declined — provider can revise |
| `REVISED` | Provider updated after rejection, can resubmit |

---

## Permissions Summary

| Endpoint | Driver | Provider | Technician |
|----------|--------|----------|------------|
| Create Request | ✅ | ❌ | ❌ |
| Accept Job | ❌ | ✅ | ❌ |
| Status Transitions | ❌ | ❌ | ✅ |
| Create Quote | ❌ | ✅ | ❌ |
| Add Quote Items | ❌ | ✅ | ❌ |
| Submit Quote | ❌ | ✅ | ❌ |
| View Quote | ✅ | ✅ | ❌ |
| Approve/Reject Quote | ✅ | ❌ | ❌ |
| Finalize Job | ❌ | ✅ | ❌ |
| Tech Job Queue | ❌ | ❌ | ✅ |
| Tech Job History | ❌ | ❌ | ✅ |
