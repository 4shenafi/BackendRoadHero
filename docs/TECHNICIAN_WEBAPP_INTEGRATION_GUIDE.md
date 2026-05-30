# Technician Web/Mobile App — Integration Guide

> **Version:** 2.0 | **Last Updated:** May 2026 | **Platform:** React (web dashboard) or Flutter (mobile)

---

## Table of Contents

1. [Platform Overview](#1-platform-overview)
2. [Who is a Technician?](#2-who-is-a-technician)
3. [Architecture Understanding](#3-architecture-understanding)
4. [Authentication](#4-authentication)
5. [Profile](#5-profile)
6. [Active Job Queue](#6-active-job-queue)
7. [Job Status Lifecycle](#7-job-status-lifecycle)
8. [Job History](#8-job-history)
9. [Cross-Role Coordination](#9-cross-role-coordination)
10. [Notifications](#10-notifications)
11. [State Machine Reference](#11-state-machine-reference)
12. [Entity Relationships](#12-entity-relationships)
13. [Error Handling](#13-error-handling)
14. [Permissions & Restrictions](#14-permissions--restrictions)
15. [Frontend Architecture Recommendations](#15-frontend-architecture-recommendations)
16. [UI/UX Behavioral Expectations](#16-uiux-behavioral-expectations)
17. [Common Mistakes](#17-common-mistakes)
18. [Implementation Roadmap](#18-implementation-roadmap)

---

## 1. Platform Overview

### What is RoadHero?

RoadHero is an **Ethiopian roadside assistance platform**. When a driver has a vehicle problem (flat tire, dead battery, engine failure), they use the RoadHero app to request help. The system connects them with a nearby **Service Provider** (garage), who dispatches a **Technician** (you) to the location to fix the problem.

### The Big Picture

```
DRIVER (Mobile App)          PROVIDER/GARAGE (Web App)       TECHNICIAN (Your App)
     │                              │                              │
     │ 1. "My car broke down!"      │                              │
     ├─────────────────────────────▶ │ 2. Sees request              │
     │                              │ 3. Accepts, assigns you ─────▶│ 4. New job!
     │                              │                              │ 5. Set EN_ROUTE
     │ 6. Sees you on map           │                              │ 7. Drive to location
     │                              │                              │ 8. Set ARRIVED
     │ 9. "Tech arrived"            │                              │ 10. Inspect vehicle
     │                              │                              │ 11. Set IN_PROGRESS
     │ 12. "Work in progress"       │                              │ 13. Fix the vehicle
     │                              │                              │ 14. Set COMPLETED
     │ 15. "Job done!"              │ 16. Finalizes + records $    │
     │ 17. Pays & reviews           │                              │
```

### Your Role in the System

As a technician, you are the **field operator**. You:
- Receive job assignments from your garage/provider
- Drive to the driver's location
- Update your status as you progress (en route → arrived → working → done)
- The driver sees your progress in real-time on their app

**You do NOT:**
- Accept or reject jobs (your provider does this)
- Create quotes or set prices (your provider does this)
- Handle payments (handled between driver and provider)
- Manage inventory or business settings

---

## 2. Who is a Technician?

### How You Got Here

1. Your garage owner (the **Provider**) registered on RoadHero
2. They added you as a technician in their system
3. The system created a login account for you: **phone number + 6-digit PIN**
4. Your garage owner gave you the PIN
5. You log in with your phone and PIN

### Your Identity

| Field | Description |
|-------|-------------|
| `full_name` | Your name (set by provider) |
| `phone_number` | Your phone (used for login) |
| `specialties` | Skills like "Engine Repair", "Towing", "Electrical" |
| `current_status` | Your real-time status (AVAILABLE, EN_ROUTE, ON_JOB, etc.) |
| `current_job` | The job you're currently assigned to (if any) |
| `rating` | Your average rating from completed jobs |
| `jobs_completed` | Lifetime completed job count |

### Your Statuses

```
AVAILABLE ──▶ EN_ROUTE ──▶ ON_JOB ──▶ AVAILABLE (after job done)
     │                                      ▲
     ▼                                      │
  OFF_DUTY                               BREAK
```

| Status | Meaning |
|--------|---------|
| `AVAILABLE` | Ready for a new job assignment |
| `EN_ROUTE` | Driving to a job location |
| `ON_JOB` | Currently working on a vehicle |
| `BREAK` | Taking a break (not available) |
| `OFF_DUTY` | Shift ended, not working |

---

## 3. Architecture Understanding

### API Base URLs

| Environment | URL |
|-------------|-----|
| Local | `http://localhost:8000` |
| Staging | `https://staging.roadhero.online` |
| Production | `https://roadhero.online` |

### Your Endpoints

All technician APIs are under:
```
/api/v1/provider/tech/
```

Plus authentication at:
```
/api/v1/provider/auth/tech/login
```

### Authentication

- **JWT tokens** (same as the rest of the platform)
- **Access token:** ~60 minutes, sent as `Authorization: Bearer <token>`
- **Refresh token:** ~7 days, used to get new access tokens
- You log in with **phone + 6-digit PIN** (not a password)

### Response Format

Every API returns:

```json
{
  "success": true,
  "message": "Description of what happened",
  "data": { ... }
}
```

Errors:
```json
{
  "success": false,
  "message": "What went wrong",
  "error_code": "MACHINE_CODE"
}
```

---

## 4. Authentication

### Login

```
POST /api/v1/provider/auth/tech/login
Content-Type: application/json
```

**No auth token needed for this endpoint.**

**Request:**
```json
{
  "phone_number": "+251922334455",
  "pin": "123456",
  "device_token": "firebase_fcm_token_for_push_notifications"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `phone_number` | Yes | Your phone number (+251...) |
| `pin` | Yes | 6-digit PIN given by your garage owner |
| `device_token` | No | FCM token — **always send this** to get push notifications |

**Response (Success):**
```json
{
  "success": true,
  "data": {
    "token": "eyJhbGciOiJIUzI...",
    "refresh": "eyJhbGciOiJIUzI...",
    "user": {
      "id": 15,
      "phone_number": "+251922334455",
      "full_name": "Dawit Haile",
      "role": "TECHNICIAN"
    },
    "technician": {
      "id": 3,
      "provider_name": "Kassa Auto Garage",
      "specialties": ["Engine Repair", "Electrical"],
      "is_active": true
    }
  }
}
```

> **Frontend:** 
> 1. Store `token` and `refresh` securely (encrypted storage / httpOnly cookie)
> 2. Use `token` in the `Authorization: Bearer <token>` header for all subsequent requests
> 3. If `is_active` is false → show "Your account has been deactivated. Contact your garage manager."

**Error codes:**
- `UNAUTHORIZED` → Wrong phone or PIN
- `ACCOUNT_DISABLED` → Deactivated by provider

### Token Refresh

When you get a 401 response, refresh your token:

```
POST /api/v1/driver/auth/token/refresh/
Content-Type: application/json
```

```json
{
  "refresh": "your_stored_refresh_token"
}
```

**Response:**
```json
{
  "access": "new_access_token_here"
}
```

> **Frontend:** Implement an automatic interceptor that catches 401 errors, calls refresh, and retries the original request. If refresh also fails → log the user out.

### Session Restoration

On app launch:
1. Check if stored tokens exist
2. Try calling `GET /tech/profile` with the stored token
3. If 200 → user is logged in, proceed to job queue
4. If 401 → try refresh. If fails → show login screen.

---

## 5. Profile

### Get Your Profile

```
GET /api/v1/provider/tech/profile
Authorization: Bearer <token>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "id": 3,
    "full_name": "Dawit Haile",
    "phone_number": "+251922334455",
    "specialties": ["Engine Repair", "Electrical"],
    "photo_url": "",
    "rating": 4.5,
    "jobs_completed": 28,
    "is_active": true,
    "current_status": "AVAILABLE",
    "current_job": null,
    "provider_name": "Kassa Auto Garage"
  }
}
```

**Key fields to display:**

| Field | Where to Show |
|-------|---------------|
| `full_name` | Header / profile page |
| `provider_name` | "Working at: Kassa Auto Garage" |
| `specialties` | Profile page, tags/chips |
| `rating` | Star display (4.5 ★) |
| `jobs_completed` | "28 jobs completed" |
| `current_status` | Status badge in header |
| `current_job` | If not null, show active job banner |

> **Frontend:** Call this on app start to check if tech has an active job. If `current_job` is not null, navigate directly to the active job screen.

---

## 6. Active Job Queue

### List Assigned Jobs

```
GET /api/v1/provider/tech/jobs
Authorization: Bearer <token>
```

Returns jobs currently assigned to you that are **not yet completed**.

**Optional filter:**
```
GET /api/v1/provider/tech/jobs?status=EN_ROUTE
```

**Response:**
```json
{
  "success": true,
  "data": {
    "results": [
      {
        "id": 42,
        "status": "ACCEPTED",
        "description": "Engine overheating near Bole Road",
        "driver": {
          "full_name": "Abebe Kebede",
          "phone_number": "+251912345678"
        },
        "vehicle": {
          "make": "Toyota",
          "model": "Corolla",
          "year": 2020,
          "plate_number": "AA-3-12345"
        },
        "category": "Engine Repair",
        "location": {
          "lat": 9.0054,
          "lng": 38.7636,
          "address": "Bole Road near Edna Mall, Addis Ababa"
        },
        "is_scheduled": false,
        "scheduled_time": null,
        "eta_minutes": 15,
        "created_at": "2026-05-15T10:00:00Z",
        "accepted_at": "2026-05-15T10:02:00Z"
      }
    ]
  }
}
```

**What each job field means:**

| Field | Description | How to Use |
|-------|-------------|------------|
| `id` | Job ID | Used in status update API |
| `status` | Current status | Determines available actions |
| `description` | Driver's problem description | Show prominently |
| `driver.full_name` | Customer name | Display at top |
| `driver.phone_number` | Customer phone | "Call Customer" button |
| `vehicle` | Car details | Show make/model/plate |
| `category` | Service type | Icon + label |
| `location` | GPS + address | Map pin + navigation button |
| `is_scheduled` | Emergency vs appointment | Show badge |
| `scheduled_time` | When appointment is | Show if scheduled |
| `eta_minutes` | Your estimated arrival | Countdown timer |

> **Frontend:** 
> - If there's 1 active job → show it as full-screen job card with action buttons
> - If 0 jobs → show "No active jobs. Waiting for assignment..."
> - Poll every 30 seconds for new assignments
> - On push notification "New job assigned" → refresh immediately

---

## 7. Job Status Lifecycle

This is the **core of your app**. Your main job is to update the status as you progress.

### Update Job Status

```
PATCH /api/v1/provider/tech/jobs/{job_id}/status
Authorization: Bearer <token>
Content-Type: application/json
```

```json
{
  "status": "EN_ROUTE"
}
```

### Status Progression

You update statuses in this **exact order**:

```
ACCEPTED ──▶ EN_ROUTE ──▶ ARRIVED ──▶ IN_PROGRESS ──▶ COMPLETED
              (driving)   (on site)    (working)       (done)
```

**Some jobs may include diagnosis:**
```
ACCEPTED ──▶ EN_ROUTE ──▶ ARRIVED ──▶ DIAGNOSING ──▶ IN_PROGRESS ──▶ COMPLETED
```

> The DIAGNOSING step happens when the provider creates a quote. You may or may not need to set this manually — check with your provider.

### Step-by-Step Guide

#### Step 1: EN_ROUTE — "I'm on my way"

```json
{ "status": "EN_ROUTE" }
```

**When to trigger:** As soon as you start driving to the location.

**What happens:**
- Driver's app shows your location on a live map
- Driver sees your ETA
- Your technician status changes to `EN_ROUTE`

> **Frontend:** Show a big "Start Navigation" button that:
> 1. Calls the status update API
> 2. Opens Google Maps/Waze with the job's GPS coordinates
> 3. Shows a "driving" indicator

#### Step 2: ARRIVED — "I'm here"

```json
{ "status": "ARRIVED" }
```

**When to trigger:** When you reach the driver's location.

**What happens:**
- Driver gets a "Technician has arrived" notification
- Driver's live tracking stops
- Your status changes to `ON_JOB`

> **Frontend:** Show "I've Arrived" button. After tapping, show the job detail with vehicle info and problem description.

#### Step 3: IN_PROGRESS — "I'm working on it"

```json
{ "status": "IN_PROGRESS" }
```

**When to trigger:** When you start actual repair work (after any diagnosis/quote approval).

**What happens:**
- Driver sees "Work in progress"
- Timer starts for job duration tracking

> **Frontend:** Show "Start Work" button. Then show a timer and the job detail.

#### Step 4: COMPLETED — "I'm done"

```json
{ "status": "COMPLETED" }
```

**When to trigger:** When the repair is finished.

**What happens:**
- Job is marked complete
- Driver gets "Job complete" notification
- Your provider will finalize (set payment amount)
- Your `jobs_completed` counter increments
- Your technician status returns to `AVAILABLE`

> **Frontend:** Show "Complete Job" button with a confirmation dialog. After completion, navigate back to the empty queue screen.

### Important Rules

1. **You can only move forward** — EN_ROUTE → ARRIVED → IN_PROGRESS → COMPLETED
2. **You cannot skip statuses** — Must go through each step in order
3. **You cannot go backward** — Once ARRIVED, cannot go back to EN_ROUTE
4. **COMPLETED is final** — Cannot undo
5. **Each status change notifies the driver** — They see real-time updates

---

## 8. Job History

### View Completed Jobs

```
GET /api/v1/provider/tech/jobs/history
Authorization: Bearer <token>
```

Returns your completed (and cancelled) jobs, newest first.

**Response:**
```json
{
  "results": [
    {
      "id": 38,
      "status": "COMPLETED",
      "category": "Battery Jump Start",
      "driver": { "full_name": "Sara M." },
      "vehicle": { "make": "Hyundai", "model": "Tucson" },
      "completed_at": "2026-05-14T16:30:00Z",
      "total_collected": 1500.00
    }
  ]
}
```

> **Frontend:** Show a scrollable history list. Each item shows: date, service type, vehicle, and amount.

---

## 9. Cross-Role Coordination

### How Your Updates Affect the Entire System

Every status update you make triggers a chain of events across all three apps:

```
┌─────────────────────────────────────────────────────────────────────┐
│  YOU set EN_ROUTE                                                    │
│  ├── Your app: shows navigation mode                                 │
│  ├── Driver app: shows live map with your moving pin                │
│  └── Provider web: job card updates to "EN_ROUTE"                   │
├─────────────────────────────────────────────────────────────────────┤
│  YOU set ARRIVED                                                     │
│  ├── Your app: shows job detail + "Start Work" button               │
│  ├── Driver app: "Technician has arrived" banner                    │
│  └── Provider web: job card updates to "ARRIVED"                    │
├─────────────────────────────────────────────────────────────────────┤
│  PROVIDER submits quote (you may not see this step)                  │
│  ├── Driver app: shows quote review screen                          │
│  ├── Driver approves quote                                           │
│  └── You can proceed to IN_PROGRESS                                  │
├─────────────────────────────────────────────────────────────────────┤
│  YOU set IN_PROGRESS                                                 │
│  ├── Your app: shows work timer                                      │
│  ├── Driver app: "Work in progress" screen                          │
│  └── Provider web: job card updates to "IN_PROGRESS"                │
├─────────────────────────────────────────────────────────────────────┤
│  YOU set COMPLETED                                                   │
│  ├── Your app: job moves to history                                  │
│  ├── Driver app: "Job complete!" + pay/review prompts               │
│  └── Provider web: can finalize job + record revenue                │
└─────────────────────────────────────────────────────────────────────┘
```

### Timing: When Can You Proceed?

| After... | Wait for... | Then you can... |
|----------|-------------|-----------------|
| Being assigned | Push notification | Set EN_ROUTE |
| Setting ARRIVED | Provider creates quote (if needed) | Set IN_PROGRESS |
| Setting ARRIVED (no quote) | Immediate | Set IN_PROGRESS |
| Setting IN_PROGRESS | Finishing the repair | Set COMPLETED |

> **Key insight:** Sometimes your provider creates a quote after you ARRIVE and DIAGNOSE. The driver must approve the quote before you start major work. In practice, your provider will tell you when to proceed. The API allows you to set IN_PROGRESS regardless, but follow your provider's guidance.

---

## 10. Notifications

### Push Notifications You'll Receive

| Notification | Meaning | Frontend Action |
|-------------|---------|-----------------|
| "New job assigned" | Provider assigned you a job | Refresh job queue, show job card |
| "Job cancelled" | Driver or provider cancelled | Remove job from queue |
| "Appointment reminder" | Scheduled job in 2 hours | Show reminder popup |

### Handling Push (FCM)

1. On login, send your `device_token` (Firebase FCM token)
2. Register a push notification handler in your app
3. When receiving a push:
   - Parse the notification type
   - Refresh the relevant data (job queue, profile)
   - Navigate to the appropriate screen
   - Play a sound for new job assignments

---

## 11. State Machine Reference

### Job Status (What You Can Set)

| Current Status | You Can Set | Button Label |
|---------------|-------------|--------------|
| ACCEPTED | EN_ROUTE | "Start Navigation" |
| EN_ROUTE | ARRIVED | "I've Arrived" |
| ARRIVED | DIAGNOSING | "Start Diagnosis" (optional) |
| ARRIVED | IN_PROGRESS | "Start Work" |
| DIAGNOSING | IN_PROGRESS | "Start Work" |
| IN_PROGRESS | COMPLETED | "Complete Job" |

### Invalid Transitions (Will Be Rejected)

| From | Cannot Go To | Reason |
|------|-------------|--------|
| EN_ROUTE | IN_PROGRESS | Must arrive first |
| ARRIVED | COMPLETED | Must start work first |
| COMPLETED | anything | Job is finished |
| EN_ROUTE | ACCEPTED | Cannot go backward |

### Dual State Machine

The backend uses two parallel state fields:

| Field | Your Status | Provider's View |
|-------|------------|-----------------|
| `status` (legacy) | EN_ROUTE, ARRIVED, etc. | Same statuses |
| `request_stage` | IN_PROGRESS | BROADCAST → ASSIGNED → IN_PROGRESS → COMPLETED |
| `job_status` | EN_ROUTE, ARRIVED, REPAIRING, DONE | Physical progress |

> You only interact with the `status` field via the API. The backend keeps the other two in sync automatically.

---

## 12. Entity Relationships

```
YOU (Technician)
  ├── User account (phone + PIN login)
  ├── Belongs to: Provider (your garage)
  ├── Assigned jobs: ServiceRequest[] (current + historical)
  │     ├── Driver (the customer)
  │     ├── Vehicle (the car)
  │     ├── Category (type of service)
  │     ├── Location (GPS coordinates)
  │     └── Quote (price breakdown — you don't create this)
  ├── Rating (average from completed jobs)
  └── Specialties (skills list)
```

### What You Own vs. What You Don't

| You Own | You Don't Own |
|---------|---------------|
| Your job status updates | The job itself (provider accepts) |
| Your location/ETA | The quote (provider creates) |
| Your profile view | Payment collection (provider finalizes) |
| Your job history | Inventory, services, revenue |

> **IMPORTANT BACKEND RULE:** The backend API strictly restricts the Quote Engine endpoints (`POST /api/v1/provider/quotes/...`) to the `SERVICE_PROVIDER` role. Technicians are mathematically blocked from generating quotes, auto-deducting inventory, or modifying the auto-calculated final checkout cost. Those responsibilities remain strictly with the Garage Admin.

---

## 13. Error Handling

### Common Errors

| Error Code | HTTP | Meaning | What to Do |
|-----------|------|---------|-----------|
| `UNAUTHORIZED` | 401 | Token expired or invalid | Refresh token. If fails → re-login |
| `ACCOUNT_DISABLED` | 403 | Your account was deactivated | Show message: "Contact your garage manager" |
| `INVALID_TRANSITION` | 400 | Wrong status order | Refresh job data to get current status |
| `NOT_FOUND` | 404 | Job doesn't exist or not yours | Navigate back to queue |
| `VALIDATION_ERROR` | 400 | Bad request data | Show error message |

### Token Refresh Pattern

```javascript
// Pseudo-code interceptor
async function handleApiError(error) {
  if (error.status === 401) {
    const newToken = await refreshToken(storedRefreshToken);
    if (newToken) {
      // Retry original request with new token
      return retryRequest(error.originalRequest, newToken);
    } else {
      // Refresh failed — force logout
      navigateToLogin();
    }
  }
  // Show error to user
  showErrorMessage(error.message);
}
```

### Offline Handling

Technicians are often in areas with poor connectivity. Recommendations:

1. **Queue status updates** — If offline, store the status change locally and send when back online
2. **Show last known state** — Cache the current job data
3. **Retry on reconnect** — When connectivity returns, push queued updates
4. **Show connectivity indicator** — Banner showing "No internet connection"

---

## 14. Permissions & Restrictions

### What You CAN Do

| Action | API |
|--------|-----|
| Log in | `POST /auth/tech/login` |
| View your profile | `GET /tech/profile` |
| View assigned jobs | `GET /tech/jobs` |
| View job history | `GET /tech/jobs/history` |
| Update job status | `PATCH /tech/jobs/{id}/status` |

### What You CANNOT Do

| Action | Why |
|--------|-----|
| Accept/reject incoming jobs | Provider's responsibility |
| Create or edit quotes | Provider's responsibility |
| Manage inventory | Provider-only feature |
| View revenue/financials | Provider-only feature |
| Manage other technicians | Provider-only feature |
| Change your own PIN | Provider must do this |
| Access driver's full profile | Only see name + phone |

---

## 15. Frontend Architecture Recommendations

### For Mobile (Flutter)

```
lib/
├── core/
│   ├── api/
│   │   ├── api_client.dart       // Dio + interceptors
│   │   └── tech_api.dart         // All 5 endpoints
│   ├── models/
│   │   ├── job.dart              // Job data model
│   │   └── profile.dart          // Technician profile
│   └── services/
│       ├── auth_service.dart     // Login, token management
│       ├── push_service.dart     // FCM registration
│       └── location_service.dart // GPS tracking
├── screens/
│   ├── login_screen.dart
│   ├── job_queue_screen.dart     // Active jobs
│   ├── active_job_screen.dart    // Current job detail + actions
│   └── history_screen.dart       // Completed jobs
└── widgets/
    ├── status_button.dart        // Big colored action buttons
    ├── job_card.dart
    └── driver_info_card.dart
```

### For Web Dashboard (React)

```
src/
├── api/
│   └── tech.ts                   // All endpoints
├── hooks/
│   ├── useAuth.ts
│   └── useJobs.ts                // Poll + mutations
├── pages/
│   ├── Login.tsx
│   ├── ActiveJob.tsx             // Full-screen job view
│   └── History.tsx
└── components/
    ├── StatusButton.tsx          // EN_ROUTE, ARRIVED, etc.
    ├── JobCard.tsx
    └── DriverInfo.tsx
```

### Key Technical Patterns

1. **Auto-refresh** — Poll `GET /tech/jobs` every 30 seconds for new assignments
2. **Push-first** — Prefer push notifications over polling for instant updates
3. **Single active job** — Usually only 1 active job. Design for full-screen single-job view.
4. **GPS integration** — Open native maps for navigation when setting EN_ROUTE
5. **Secure storage** — Store tokens encrypted. PIN should never be stored.
6. **Offline queue** — Cache status updates when offline, send on reconnect

---

## 16. UI/UX Behavioral Expectations

### Login Screen

- Phone number input (Ethiopian format)
- 6-digit PIN input (masked)
- "Login" button
- Error message area
- No "Register" — technicians are created by providers

### Active Job Screen (Main Screen)

This is where the technician spends 90% of their time.

```
┌──────────────────────────────────────┐
│  🟢 EN_ROUTE                         │
│                                      │
│  DRIVER: Abebe Kebede                │
│  📞 +251912345678         [Call]     │
│                                      │
│  VEHICLE: Toyota Corolla 2020        │
│  Plate: AA-3-12345                   │
│                                      │
│  PROBLEM: Engine overheating         │
│  TYPE: Engine Repair 🔧              │
│                                      │
│  📍 Bole Road, Addis Ababa          │
│                          [Navigate]  │
│                                      │
│  ┌──────────────────────────────┐    │
│  │     ✅ I'VE ARRIVED          │    │
│  └──────────────────────────────┘    │
└──────────────────────────────────────┘
```

### Status Buttons

| Status | Button | Color | Confirmation? |
|--------|--------|-------|---------------|
| → EN_ROUTE | "Start Navigation" | Blue | No |
| → ARRIVED | "I've Arrived" | Green | No |
| → IN_PROGRESS | "Start Work" | Orange | Yes ("Are you sure?") |
| → COMPLETED | "Complete Job" | Green | Yes ("Mark as complete?") |

### Empty State

```
┌──────────────────────────────────────┐
│                                      │
│         🔧 No Active Jobs            │
│                                      │
│   Waiting for your garage to         │
│   assign you a job...                │
│                                      │
│   Pull down to refresh               │
│                                      │
└──────────────────────────────────────┘
```

### Job History

```
┌──────────────────────────────────────┐
│  May 14, 2026                        │
│  ├── Battery Jump Start              │
│  │   Sara M. — Hyundai Tucson        │
│  │   ✅ Completed — 1,500 ETB        │
│  │                                   │
│  ├── Flat Tire Repair                │
│  │   Yonas T. — Toyota Vitz          │
│  │   ✅ Completed — 800 ETB          │
│  │                                   │
│  May 13, 2026                        │
│  ├── Towing Service                  │
│  │   ...                             │
└──────────────────────────────────────┘
```

---

## 17. Common Mistakes

| Mistake | Correct Approach |
|---------|-----------------|
| Not sending `device_token` on login | Always send FCM token — without it, no push notifications |
| Skipping statuses (ACCEPTED → IN_PROGRESS) | Must follow the order: EN_ROUTE → ARRIVED → IN_PROGRESS |
| Not handling 401 errors | Implement auto token refresh interceptor |
| Letting user set COMPLETED accidentally | Always show confirmation dialog before completing |
| Not checking `current_job` on startup | Check profile on launch — resume active job if exists |
| Polling too fast | 30 seconds is sufficient for job queue |
| Not showing offline indicator | Technicians move through areas with poor signal |
| Storing PIN in app | Never persist the PIN — only store tokens |
| Not opening native maps for navigation | Use deep links to Google Maps with job coordinates |
| Ignoring `is_active: false` on login | Show deactivation message, don't let them proceed |

---

## 18. Implementation Roadmap

### Phase 1: Authentication (Day 1-2)
1. Login screen (phone + PIN)
2. Token storage (secure)
3. Token refresh interceptor
4. Session restoration on app launch
5. Logout functionality

### Phase 2: Job Queue (Day 3-4)
6. Active job queue screen
7. Empty state when no jobs
8. Auto-refresh (polling every 30s)
9. Push notification setup (FCM)
10. Push → navigate to job

### Phase 3: Job Execution (Day 5-7)
11. Active job detail screen
12. Status update buttons (EN_ROUTE → ARRIVED → IN_PROGRESS → COMPLETED)
13. Confirmation dialogs for critical actions
14. "Call Driver" button (tel: deep link)
15. "Navigate" button (maps deep link)
16. Error handling for invalid transitions

### Phase 4: Profile & History (Day 8-9)
17. Profile screen
18. Job history list
19. Job history detail

### Phase 5: Polish (Day 10)
20. Offline handling
21. Loading states
22. Error states
23. Connectivity indicator
24. Sound alerts for new assignments

> **Total estimated effort: ~10 days for an experienced developer**

---

## API Quick Reference

| # | Method | Endpoint | Auth | Purpose |
|---|--------|----------|------|---------|
| 1 | POST | `/api/v1/provider/auth/tech/login` | None | Login with phone + PIN |
| 2 | GET | `/api/v1/provider/tech/profile` | Bearer | Get your profile |
| 3 | GET | `/api/v1/provider/tech/jobs` | Bearer | List active assigned jobs |
| 4 | GET | `/api/v1/provider/tech/jobs/history` | Bearer | List completed jobs |
| 5 | PATCH | `/api/v1/provider/tech/jobs/{id}/status` | Bearer | Update job status |
| 6 | POST | `/api/v1/driver/auth/token/refresh/` | None | Refresh expired token |

**That's it — 6 endpoints.** The technician app is intentionally simple and focused.

---

*End of Technician Web/Mobile App Integration Guide*
