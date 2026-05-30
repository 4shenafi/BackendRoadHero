# RoadHero API — Postman Collection v2.0

## Files

| File | Purpose |
|------|---------|
| `RoadHero_API_v2.postman_collection.json` | Complete API collection (174 requests) |
| `RoadHero_local.postman_environment.json` | Local dev environment (`localhost:8000`) |
| `RoadHero_staging.postman_environment.json` | Staging environment |
| `RoadHero_production.postman_environment.json` | Production environment |
| `generate_v2.py` | Generator script — re-run to regenerate |
| `AUDIT_REPORT.md` | Legacy → v2.0 audit & migration report |

## Quick Start

1. **Import** collection + one environment into Postman
2. Set `base_url` in the environment (e.g. `http://localhost:8000`)
3. Run **Driver App → 02 Authentication → Register** then **Verify OTP** — tokens auto-save
4. Run **Provider Web App → 01 Authentication → Register** then **Login** — tokens auto-save
5. Execute requests **sequentially within each folder** — they follow the real product flow

## Collection Structure

```
├── Driver App (48 requests)
│   ├── 01 — Meta & Reference Data
│   ├── 02 — Authentication
│   ├── 03 — Profile & Settings
│   ├── 04 — Vehicle Management
│   ├── 05 — Provider Discovery
│   ├── 06 — Service Requests & Appointments
│   ├── 07 — Payments
│   ├── 08 — Favorites
│   ├── 09 — Notifications
│   ├── 10 — Utilities
│   └── 11 — Support & Disputes
├── Provider Web App (82 requests)
│   ├── 01 — Authentication
│   ├── 02 — Onboarding
│   ├── 03 — Dashboard
│   ├── 04 — Profile & Settings
│   ├── 05 — Service Catalog
│   ├── 06 — Technician Management
│   ├── 07 — Inventory
│   ├── 08 — Job Queue
│   ├── 09 — Quote Engine
│   ├── 10 — Revenue Journal
│   ├── 11 — Subscriptions
│   ├── 12 — Availability & Scheduling
│   ├── 13 — Reviews
│   ├── 14 — Notifications
│   ├── 15 — Analytics
│   ├── 16 — Utilities
│   └── 17 — Support & Disputes
├── Technician App (7 requests)
├── Admin Panel (6 requests)
├── Legacy & Shared APIs (30 requests)
└── Webhooks (1 request)
```

## Authentication

| Role | Token Variable | How to Obtain |
|------|---------------|---------------|
| Driver | `{{access_token}}` | Driver Register → Verify OTP, or Driver Login |
| Provider | `{{provider_access_token}}` | Provider Register or Provider Login |
| Technician | `{{tech_access_token}}` | Technician Login with PIN |
| Admin | `{{access_token}}` | Login as admin user via Legacy Login |

Login/register responses **auto-save tokens** via post-response scripts.

## Environment Variables

| Variable | Description | Auto-populated |
|----------|-------------|----------------|
| `base_url` | API base URL | No — set manually |
| `access_token` | Driver JWT | Yes — on login/register |
| `refresh_token` | Driver refresh token | Yes |
| `provider_access_token` | Provider JWT | Yes |
| `provider_refresh_token` | Provider refresh token | Yes |
| `tech_access_token` | Technician JWT | Yes |
| `otp_code` | OTP from register/forgot-password | Yes |
| `driver_id` | Current driver user ID | Yes |
| `provider_id` | Current provider user ID | Yes |
| `vehicle_id` | Last created vehicle | Yes |
| `request_id` | Last created service request | Yes |
| `job_id` | Job ID for provider operations | Set manually |
| `quote_id` | Last created quote | Yes |
| `part_id` | Last created spare part | Yes |
| `technician_id` | Last created technician | Yes |
| `thread_id` | Last created support thread | Yes |
| `review_id` | Last created review | Yes |

## Recommended Testing Order

### Full E2E Flow

1. **Driver registers** → OTP verified → token saved
2. **Driver adds vehicle** → vehicle_id saved
3. **Provider registers** → onboarding steps → goes online
4. **Provider sets availability** slots
5. **Driver finds nearby providers** → picks one
6. **Driver creates service request** (emergency or scheduled)
7. **Provider accepts job** → assigns technician
8. **Provider creates quote** → adds line items → submits
9. **Driver approves quote** → payment flow
10. **Technician updates status** (EN_ROUTE → ARRIVED → IN_PROGRESS → COMPLETED)
11. **Provider finalizes job**
12. **Driver submits review**

## Regenerating

```bash
cd postman/
python3 generate_v2.py
```
