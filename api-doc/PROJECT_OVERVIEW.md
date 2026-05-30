# RoadHero — Project Overview

**RoadHero** is an on-demand roadside assistance platform connecting **Drivers** with **Service Providers** (garages) and their **Technicians** — like Uber, but for car repairs.

---

## Three User Roles

| Role | App | What They Do |
|------|-----|-------------|
| 🚗 **Driver** | Mobile App | Requests roadside help, picks a nearby garage, approves quotes, pays |
| 🔧 **Provider** | Web/Mobile | Owns the garage — accepts jobs, manages technicians, creates quotes, tracks revenue |
| 👨‍🔧 **Technician** | Mobile App | Works for a provider — drives to the car, diagnoses, repairs, updates status |

---

## End-to-End Workflow

```
Driver                    Provider                  Technician
  │                          │                          │
  ├─ 1. Request Help ──────▶│                          │
  │   (pick garage,          │                          │
  │    describe issue)       │                          │
  │                          ├─ 2. Accept + Assign ───▶│
  │                          │   Tech                   │
  │                          │                          ├─ 3. EN_ROUTE
  │                          │                          ├─ 4. ARRIVED
  │                          │                          ├─ 5. DIAGNOSING
  │                          │                          │
  │                          ├─ 6. Create Quote ───────│
  │                          │   (parts from inventory  │
  │                          │    + labor costs)         │
  │◀── 7. Receive Quote ────├─ 8. Submit to Driver     │
  │   (itemized breakdown)   │                          │
  ├─ 9. Approve/Reject ───▶│                          │
  │                          │                          ├─ 10. IN_PROGRESS
  │                          │                          ├─ 11. COMPLETED
  │                          ├─ 12. Finalize ──────────│
  │                          │   (record payment)       │
  ├─ 13. Leave Review       │                          │
  │                          │                          │
```

---

## Key Features

### Driver Side
- **Provider Discovery** — Find nearby garages by location, rating, service type
- **AI Diagnostics** — Describe symptoms, get AI-powered diagnosis suggestions
- **Real-time Tracking** — Track technician location and job status
- **Quote Approval** — See itemized breakdown before agreeing to pay
- **Review System** — Rate garages after service

### Provider Side
- **Job Queue** — Accept/reject incoming requests, assign to specific technicians
- **Technician Management** — Create sub-accounts with PIN login for staff
- **Quote Engine** — Build itemized quotes with labor + spare parts from inventory
- **Inventory Management** — Track spare parts stock, auto-deduct on quote approval
- **Revenue Tracking** — Log app jobs + walk-in revenue, export CSV reports
- **Analytics Dashboard** — Revenue trends, top-selling parts, tech performance
- **Subscription System** — Pay to list on the platform

### Technician Side
- **Job Queue** — See assigned jobs, filtered by active status
- **Status Updates** — EN_ROUTE → ARRIVED → DIAGNOSING → IN_PROGRESS → COMPLETED
- **Job History** — View completed jobs and earnings

---

## Quote Engine (Core Feature)

The quote engine is the payment negotiation layer between the garage and the driver:

1. **Provider creates quote** after technician diagnosis
2. **Adds line items** — two types:
   - `PART` — can link to inventory (`spare_part` field) for **auto stock deduction**
   - `LABOR` — manual entry for service work
3. **Submits to driver** — driver gets push notification with total
4. **Driver approves or rejects** — on approval, linked inventory decreases automatically
5. **If rejected** — provider can revise and resubmit

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Django + DRF (Python) |
| Database | PostgreSQL + PostGIS |
| Auth | JWT (SimpleJWT) |
| Push Notifications | Firebase Cloud Messaging |
| File Storage | AWS S3 |
| Payment Gateway | Chapa |
| AI Diagnostics | OpenAI GPT |
| Hosting | AWS EC2 + Docker |
| Domain | roadhero.online |

---

## API Structure

```
/api/v1/driver/    → Driver mobile app endpoints
/api/v1/provider/  → Provider web/mobile endpoints
  └── /tech/       → Technician sub-app endpoints
  └── /quotes/     → Quote engine endpoints
  └── /jobs/       → Job lifecycle endpoints
```

**Auth tokens:** Each role gets its own JWT. Provider creates technician sub-accounts with PIN-based login.

---

## Live & Tested

All workflows are **deployed and verified** on `https://roadhero.online` with full end-to-end curl tests covering all 3 user roles, status transitions, quote creation, inventory deduction, and payment finalization.
