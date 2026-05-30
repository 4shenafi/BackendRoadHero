# Driver App — Simplified Appointment Integration Guide

> **Last Updated:** 2026-05-18  
> **Base URL:** `https://roadhero.online/api/v1`  
> **Auth:** Bearer JWT token in `Authorization` header

---

## Overview

Scheduled appointments (garage visits) now follow a **simplified 3-state lifecycle** that is completely separate from the complex emergency dispatch pipeline. The driver books a time, the provider approves it, service happens at the garage, and payment is collected.

### Appointment vs Emergency Comparison

| Step | Emergency (Roadside) | Appointment (Garage) |
|------|---------------------|---------------------|
| 1 | PENDING | PENDING |
| 2 | ACCEPTED | **ACCEPTED** ✅ |
| 3 | EN_ROUTE | ~~skipped~~ |
| 4 | ARRIVED | ~~skipped~~ |
| 5 | DIAGNOSING | ~~skipped~~ |
| 6 | QUOTE_PENDING | ~~skipped~~ |
| 7 | IN_PROGRESS | **IN_PROGRESS** ✅ |
| 8 | COMPLETED | **COMPLETED** ✅ |
| 9 | Payment | **Payment** ✅ |

---

## 1. Creating an Appointment

```
POST /driver/requests
```

**Request Body:**
```json
{
  "provider_id": 12,
  "service_type_id": 3,
  "vehicle_id": 5,
  "description": "Oil change and tire rotation",
  "is_scheduled": true,
  "scheduled_time": "2026-05-20T10:00:00+03:00",
  "location": {
    "lat": 9.0192,
    "lng": 38.7525,
    "address": "Bole, Addis Ababa"
  }
}
```

> **Key fields:**  
> - `is_scheduled: true` — this flags the request as an appointment  
> - `scheduled_time` — must be at least **2 hours** in the future  
> - `provider_id` — optional; if omitted, the system broadcasts to nearby providers

**Validation Rules:**
- Provider must be online and have an availability slot matching the requested day/time
- Provider must not have hit `max_concurrent_jobs` for that slot
- Provider must not be on their `ProviderUnavailability` list for that date

**Success Response (201):**
```json
{
  "success": true,
  "data": {
    "request_id": 42,
    "status": "PENDING"
  }
}
```

---

## 2. Listing Appointments

```
GET /driver/requests?status_group=scheduled
```

Returns all active scheduled appointments, ordered by `scheduled_time` ascending.

**Response fields per item:**
```json
{
  "request_id": 42,
  "status": "ACCEPTED",
  "is_scheduled": true,
  "scheduled_time": "2026-05-20T10:00:00+03:00",
  "provider": { "id": 12, "business_name": "Bole Auto", "phone": "..." },
  "service_type": { "id": 3, "name": "Oil Change" },
  "vehicle": { "id": 5, "make": "Toyota", "model": "Corolla" },
  "quote": null,
  "payment": null,
  "created_at": "...",
  "accepted_at": "...",
  "completed_at": null
}
```

> **Tip:** Use `status_group=active` to get both emergency and appointment requests together.

---

## 3. Appointment State Timeline (UI)

For appointment requests (`is_scheduled: true`), show only **3 steps** in the timeline:

```
┌──────────┐     ┌──────────────┐     ┌───────────┐
│ Accepted │────▶│ In Progress  │────▶│ Completed │
└──────────┘     └──────────────┘     └───────────┘
```

**How to detect appointment type in the response:**
```dart
if (request['is_scheduled'] == true) {
  // Show simplified 3-step timeline
} else {
  // Show full emergency timeline (EN_ROUTE → ARRIVED → DIAGNOSING → ...)
}
```

### Status Meanings for Appointments

| Status | What Happened | UI Display |
|--------|--------------|------------|
| `PENDING` | Driver submitted booking | "Waiting for provider confirmation" |
| `ACCEPTED` | Provider confirmed the appointment | "Appointment confirmed for [date]" |
| `IN_PROGRESS` | Vehicle is being serviced at the garage | "Service in progress" |
| `COMPLETED` | Service finished, ready for payment | "Service complete — Pay now" |
| `CANCELLED` | Either party cancelled | "Appointment cancelled" |

---

## 4. Rescheduling an Appointment

```
PATCH /driver/requests/{id}/reschedule
```

**Request Body:**
```json
{
  "scheduled_time": "2026-05-21T14:00:00+03:00"
}
```

**Rules:**
- Only works on `PENDING` or `ACCEPTED` appointments
- New time must be 2+ hours in the future
- Provider availability is re-validated automatically
- Provider receives a push notification about the reschedule

---

## 5. Cancelling an Appointment

```
PATCH /driver/requests/{id}/cancel
```

**Request Body:**
```json
{
  "reason": "Schedule conflict"
}
```

Works on any non-terminal status. The state machine handles the transition.

---

## 6. Tracking (Simplified)

```
GET /driver/requests/{id}/tracking
```

For **appointments**, this returns a minimal payload (no GPS/ETA data):

```json
{
  "success": true,
  "data": {
    "status": "IN_PROGRESS",
    "eta_minutes": null
  }
}
```

> The mobile app should **not** show a map/live tracking view for appointments.  
> Instead, just poll this endpoint to detect when status changes to `COMPLETED`.

---

## 7. Payment (After Completion)

Once the provider finalizes the job (status becomes `COMPLETED`), the driver can pay.

### Option A: Chapa (Digital)
```
POST /driver/requests/{id}/pay/chapa
```

**Request Body (optional):**
```json
{
  "amount": 1500.00,
  "callback_url": "https://roadhero.online/api/v1/webhooks/chapa",
  "return_url": "roadhero://payment/complete"
}
```

> If `amount` is omitted, it falls back to `total_collected` → approved quote total.

**Response:**
```json
{
  "success": true,
  "data": {
    "checkout_url": "https://checkout.chapa.co/...",
    "tx_ref": "RHDRV-1716040000-abc123",
    "payment_id": 7
  }
}
```

Open `checkout_url` in a WebView. Chapa redirects to `return_url` after completion.

### Option B: Cash / Manual
```
POST /driver/requests/{id}/pay/manual
```

```json
{
  "method": "CASH",
  "amount": 1500.00,
  "reference_note": "Paid at garage"
}
```

---

## 8. Reviewing the Provider

After payment, the driver can leave a review:

```
POST /driver/requests/{id}/reviews
```

```json
{
  "rating": 5,
  "comment": "Great service, very professional",
  "tags": ["Professional", "Fair Price", "Fast Service"]
}
```

To check if a review already exists:
```
GET /driver/requests/{id}/reviews
```

---

## Flutter Integration Checklist

- [ ] When creating a request, pass `is_scheduled: true` and `scheduled_time`
- [ ] On the request list screen, check `is_scheduled` to render the correct timeline
- [ ] For appointments, show a **3-step** progress bar (Accepted → In Progress → Completed)
- [ ] For appointments, **hide** the map/tracking view — just show status text
- [ ] Show a "Reschedule" button when status is `PENDING` or `ACCEPTED`
- [ ] Show a "Pay Now" button when status is `COMPLETED`
- [ ] After payment, show "Leave Review" prompt
