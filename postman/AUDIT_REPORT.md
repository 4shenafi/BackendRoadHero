# RoadHero Postman Collection — Legacy Audit Report

## Migration: v1 (Legacy) → v2.0

| Metric | Legacy (v1) | New (v2.0) |
|--------|-------------|------------|
| Total requests | ~160 | 174 |
| Valid production requests | ~95 | 174 |
| Negative/error test requests | ~65 | 0 (removed) |
| Top-level folders | 2 | 6 |
| Environments | 1 (Production) | 3 (Local, Staging, Production) |
| Auto-saved variables | ~3 | 15+ |

## Removed: ~65 Negative Test Requests

All `(Missing Fields)`, `(Invalid)`, `(Not Found)`, `(Duplicate)`, `(Unauthorized)`, `(Expired)` variants removed per requirements. Developers can modify valid requests to test failure cases.

## Removed: AI Diagnostics (3 requests)

`Diagnose (With Vehicle)`, `Diagnose (Without Vehicle)`, `Diagnose (Missing Symptoms)` — AI is now handled entirely on the frontend.

## Removed: Payment Method Stubs (2 requests)

`Telebirr Initiate`, `Telebirr Verify` — not implemented in current backend.

## New Endpoints Added

| Endpoint | Description |
|----------|-------------|
| `PATCH /requests/{id}/reschedule` | Reschedule an appointment |
| `GET /requests/?status_group=scheduled` | Filter driver's scheduled appointments |
| `GET /provider/jobs/?status=scheduled` | Filter provider's upcoming appointments |
| `GET/POST/DELETE /provider/availability/` | Weekly availability slot CRUD |
| `GET/POST/DELETE /provider/availability/unavailable/` | One-off closure date CRUD |
| `POST /provider/reviews/{id}/resolve` | Mark review as resolved |
| `POST /requests/{id}/pay/chapa` | Chapa payment initiation |
| `POST /requests/{id}/pay/manual` | Cash/manual payment confirmation |

## Organization Improvements

- **6 top-level folders** by role: Driver, Provider, Technician, Admin, Legacy, Webhooks
- **Numbered sub-folders** (01–17) for sequential execution order
- **Consistent naming**: `Role - Action` format throughout
- **Workflow descriptions** on every folder and request
- **Auto-token capture** on all login/register endpoints
- **Auto-ID capture** on all create endpoints (vehicle_id, request_id, quote_id, etc.)
- **Legacy APIs** isolated in their own folder with deprecation notes
- **3 environments** for Local, Staging, Production
