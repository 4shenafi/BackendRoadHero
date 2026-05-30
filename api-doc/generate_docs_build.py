#!/usr/bin/env python3
"""
Build all RoadHero API documentation HTML pages.
Run: python api-doc/generate_docs_build.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_docs import page, endpoint_block, write_page

print("🔨 Building RoadHero API Documentation...\n")

# ════════════════════════════════════════════════════════════════
# INDEX PAGE
# ════════════════════════════════════════════════════════════════
write_page("index.html", page("Overview", "index.html", '''
<div class="page-header">
  <h1>RoadHero API Documentation</h1>
  <p class="subtitle">Complete integration guide for the RoadHero roadside assistance platform. Build driver apps, provider dashboards, and integrations with our REST API.</p>
</div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
  <p><strong>Base URL:</strong> <code class="inline-code">https://roadhero.online/api/v1/</code></p>
  <p class="mb-0"><strong>Version:</strong> v1 &nbsp;|&nbsp; <strong>Format:</strong> JSON &nbsp;|&nbsp; <strong>Auth:</strong> JWT Bearer Token</p>
</div></div>

<h2>API Overview</h2>
<p>The RoadHero API is divided into two main sections:</p>
<div class="card-grid">
  <div class="card"><div class="card-icon"><i data-lucide="car-front"></i></div><h3>Driver API</h3><p>35+ endpoints for driver mobile app: authentication, vehicle management, provider discovery, service requests, payments, AI diagnostics, favorites, notifications, and support.</p></div>
  <div class="card"><div class="card-icon"><i data-lucide="wrench"></i></div><h3>Provider API</h3><p>40+ endpoints for provider web dashboard: onboarding, job queue, technician management, inventory, revenue tracking, subscriptions, reviews, and support.</p></div>
</div>

<h2>Quick Start</h2>
<div class="steps">
  <div class="step"><h3>Register a Driver</h3>
    <div class="code-block"><pre>POST /api/v1/driver/auth/register
{
  "phone_number": "+251911223344",
  "full_name": "Abebe Kebede",
  "password": "SecurePass123!"
}</pre></div>
  </div>
  <div class="step"><h3>Verify OTP</h3>
    <div class="code-block"><pre>POST /api/v1/driver/auth/verify-otp
{ "phone_number": "+251911223344", "otp": "123456" }</pre></div>
  </div>
  <div class="step"><h3>Login & Get Token</h3>
    <div class="code-block"><pre>POST /api/v1/driver/auth/login
{ "phone_number": "+251911223344", "password": "SecurePass123!" }

// Response → { "token": "eyJ...", "refresh": "eyJ..." }</pre></div>
  </div>
  <div class="step"><h3>Use Token in Requests</h3>
    <div class="code-block"><pre>GET /api/v1/driver/users/me
Authorization: Bearer eyJ...</pre></div>
  </div>
</div>

<h2>Endpoint Summary</h2>
<table>
  <thead><tr><th>Section</th><th>Base Path</th><th>Endpoints</th><th>Description</th></tr></thead>
  <tbody>
    <tr><td>Driver Auth</td><td><code>/api/v1/driver/auth/</code></td><td>7</td><td>Register, login, OTP, password reset</td></tr>
    <tr><td>Driver Profile</td><td><code>/api/v1/driver/users/</code></td><td>5</td><td>Profile, settings, payment methods</td></tr>
    <tr><td>Driver Vehicles</td><td><code>/api/v1/driver/vehicles/</code></td><td>3</td><td>Vehicle CRUD</td></tr>
    <tr><td>Provider Discovery</td><td><code>/api/v1/driver/providers/</code></td><td>3</td><td>Nearby search, detail, spare parts</td></tr>
    <tr><td>Service Requests</td><td><code>/api/v1/driver/requests/</code></td><td>9</td><td>Create, track, cancel, rebook, review, payments</td></tr>
    <tr><td>Driver Misc</td><td><code>/api/v1/driver/</code></td><td>6</td><td>AI, favorites, notifications, utils</td></tr>
    <tr><td>Meta Data</td><td><code>/api/v1/driver/meta/</code></td><td>3</td><td>Makes, models, service types</td></tr>
    <tr><td>Driver Support</td><td><code>/api/v1/driver/support/</code></td><td>4</td><td>Support & dispute threads, messages</td></tr>
    <tr><td>Provider Auth</td><td><code>/api/v1/provider/auth/</code></td><td>2</td><td>Register, login</td></tr>
    <tr><td>Onboarding</td><td><code>/api/v1/provider/onboarding/</code></td><td>3</td><td>Business, location, verification</td></tr>
    <tr><td>Dashboard</td><td><code>/api/v1/provider/dashboard/</code></td><td>1</td><td>Metrics overview</td></tr>
    <tr><td>Profile</td><td><code>/api/v1/provider/profile/</code></td><td>6</td><td>Settings, availability, notification prefs, password</td></tr>
    <tr><td>Services</td><td><code>/api/v1/provider/services/</code></td><td>3</td><td>Service catalog CRUD</td></tr>
    <tr><td>Technicians</td><td><code>/api/v1/provider/technicians/</code></td><td>4</td><td>Technician CRUD</td></tr>
    <tr><td>Inventory</td><td><code>/api/v1/provider/inventory/</code></td><td>4</td><td>Spare parts management</td></tr>
    <tr><td>Jobs</td><td><code>/api/v1/provider/jobs/</code></td><td>5</td><td>Accept, reject, status, finalize</td></tr>
    <tr><td>Revenue</td><td><code>/api/v1/provider/revenue/</code></td><td>3</td><td>Transactions, walk-in, export</td></tr>
    <tr><td>Subscriptions</td><td><code>/api/v1/provider/subscriptions/</code></td><td>3</td><td>Status, proof, payment</td></tr>
    <tr><td>Reviews</td><td><code>/api/v1/provider/reviews/</code></td><td>3</td><td>List, reply, resolve</td></tr>
    <tr><td>Provider Misc</td><td><code>/api/v1/provider/</code></td><td>3</td><td>Messages, notifications, utils</td></tr>
    <tr><td>Provider Support</td><td><code>/api/v1/provider/support/</code></td><td>5</td><td>Threads, messages, resolution</td></tr>
    <tr><td>Webhooks</td><td><code>/api/v1/webhooks/</code></td><td>1</td><td>Chapa payment callback</td></tr>
    <tr style="background:rgba(74,222,128,0.08);"><td>🆕 Tech Auth</td><td><code>/api/v1/provider/auth/tech/</code></td><td>2</td><td>PIN-based technician login + creation</td></tr>
    <tr style="background:rgba(74,222,128,0.08);"><td>🆕 Quote Engine</td><td><code>/api/v1/provider/quotes/</code></td><td>7</td><td>Create, items, submit, approve/reject</td></tr>
    <tr style="background:rgba(74,222,128,0.08);"><td>🆕 Technician App</td><td><code>/api/v1/provider/tech/</code></td><td>4</td><td>Profile, jobs, status updates, history</td></tr>
    <tr style="background:rgba(74,222,128,0.08);"><td>🆕 Analytics</td><td><code>/api/v1/provider/analytics/</code></td><td>3</td><td>Revenue, top parts, tech performance</td></tr>
  </tbody>
</table>
'''))

# ════════════════════════════════════════════════════════════════
# AUTHENTICATION PAGE
# ════════════════════════════════════════════════════════════════
write_page("authentication.html", page("Authentication", "authentication.html", '''
<div class="page-header">
  <h1><i data-lucide="shield-check" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-primary);"></i> Authentication</h1>
  <p class="subtitle">RoadHero uses JWT (JSON Web Tokens) for authentication. All protected endpoints require a valid Bearer token.</p>
</div>

<h2>Authentication Flow</h2>
<div class="flow">
  <div class="flow-step">1. Register</div><span class="flow-arrow">→</span>
  <div class="flow-step">2. Verify OTP</div><span class="flow-arrow">→</span>
  <div class="flow-step">3. Login</div><span class="flow-arrow">→</span>
  <div class="flow-step">4. Get JWT</div><span class="flow-arrow">→</span>
  <div class="flow-step">5. Use Bearer Token</div>
</div>

<h2>Token Types</h2>
<table>
  <thead><tr><th>Token</th><th>Purpose</th><th>Lifetime</th><th>Usage</th></tr></thead>
  <tbody>
    <tr><td><code>access</code></td><td>API authentication</td><td>~60 minutes</td><td><code>Authorization: Bearer {token}</code></td></tr>
    <tr><td><code>refresh</code></td><td>Get new access token</td><td>~7 days</td><td>POST to <code>/auth/token/refresh/</code></td></tr>
  </tbody>
</table>

<h2>Using Tokens</h2>
<p>Include the access token in the <code class="inline-code">Authorization</code> header of every protected request:</p>
<div class="code-block"><div class="code-header"><span class="label">HTTP Header</span></div>
<pre>Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjoxLCJyb2xlIjoiRFJJVkVSIn0...</pre>
</div>

<h2>Refreshing Tokens</h2>
<p>When your access token expires (HTTP 401), use the refresh token to get a new one:</p>
<div class="code-block"><pre>POST /api/v1/driver/auth/token/refresh/
Content-Type: application/json

{ "refresh": "eyJhbGci..." }

// Response:
{ "status": "success", "data": { "access": "eyJ_new_token..." } }</pre>
</div>

<div class="callout callout-warning"><span class="callout-icon"><i data-lucide="alert-triangle" style="width:18px;height:18px;"></i></span><div>
  <p><strong>Token Expiry:</strong> Always implement token refresh logic. When you receive a <code>401 Unauthorized</code>, attempt a token refresh before prompting re-login.</p>
</div></div>

<h2>Driver vs Provider Authentication</h2>
<p>Drivers and providers have separate auth endpoints but identical token mechanics:</p>
<table>
  <thead><tr><th>Role</th><th>Register</th><th>Login</th><th>Token Refresh</th></tr></thead>
  <tbody>
    <tr><td><span class="perm-badge perm-driver">Driver</span></td><td><code>/api/v1/driver/auth/register</code></td><td><code>/api/v1/driver/auth/login</code></td><td><code>/api/v1/driver/auth/token/refresh/</code></td></tr>
    <tr><td><span class="perm-badge perm-provider">Provider</span></td><td><code>/api/v1/provider/auth/register</code></td><td><code>/api/v1/provider/auth/login</code></td><td>Same token mechanism</td></tr>
  </tbody>
</table>

<h2>Common Authentication Errors</h2>
<table>
  <thead><tr><th>Status</th><th>Error Code</th><th>Cause</th><th>Fix</th></tr></thead>
  <tbody>
    <tr><td>401</td><td><code>UNAUTHORIZED</code></td><td>Missing or invalid token</td><td>Include valid Bearer token</td></tr>
    <tr><td>401</td><td><code>TOKEN_EXPIRED</code></td><td>Access token expired</td><td>Refresh using refresh token</td></tr>
    <tr><td>403</td><td><code>FORBIDDEN</code></td><td>Wrong role (driver vs provider)</td><td>Use correct role's token</td></tr>
    <tr><td>400</td><td><code>INVALID_CREDENTIALS</code></td><td>Wrong phone/password</td><td>Verify credentials</td></tr>
  </tbody>
</table>
'''))

# ════════════════════════════════════════════════════════════════
# CONCEPTS PAGE
# ════════════════════════════════════════════════════════════════
write_page("concepts.html", page("Core Concepts", "concepts.html", '''
<div class="page-header">
  <h1><i data-lucide="lightbulb" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-primary);"></i> Core Concepts</h1>
  <p class="subtitle">Understand the patterns and conventions used across all RoadHero API endpoints.</p>
</div>

<h2>Response Format</h2>
<p>All responses follow a consistent JSON envelope:</p>
<div class="code-block"><div class="code-header"><span class="label">Success Response</span></div>
<pre>{
  "status": "success",
  "message": "Operation completed.",
  "data": { ... }
}</pre></div>
<div class="code-block"><div class="code-header"><span class="label">Error Response</span></div>
<pre>{
  "status": "error",
  "message": "Human-readable error description.",
  "error_code": "MACHINE_READABLE_CODE"
}</pre></div>

<h2>HTTP Status Codes</h2>
<table>
  <thead><tr><th>Code</th><th>Meaning</th><th>When Used</th></tr></thead>
  <tbody>
    <tr><td><span class="response-status status-2xx">200</span></td><td>OK</td><td>Successful GET, PUT, PATCH</td></tr>
    <tr><td><span class="response-status status-2xx">201</span></td><td>Created</td><td>Successful POST (resource created)</td></tr>
    <tr><td><span class="response-status status-4xx">400</span></td><td>Bad Request</td><td>Validation error, missing fields</td></tr>
    <tr><td><span class="response-status status-4xx">401</span></td><td>Unauthorized</td><td>Missing or invalid token</td></tr>
    <tr><td><span class="response-status status-4xx">403</span></td><td>Forbidden</td><td>Wrong role or permission denied</td></tr>
    <tr><td><span class="response-status status-4xx">404</span></td><td>Not Found</td><td>Resource does not exist</td></tr>
    <tr><td><span class="response-status status-4xx">409</span></td><td>Conflict</td><td>Duplicate resource (e.g. favorite already exists)</td></tr>
    <tr><td><span class="response-status status-5xx">500</span></td><td>Server Error</td><td>Unexpected server failure</td></tr>
    <tr><td><span class="response-status status-5xx">503</span></td><td>Unavailable</td><td>External service down (e.g. AI)</td></tr>
  </tbody>
</table>

<h2>Pagination</h2>
<p>List endpoints return paginated results using DRF's standard pagination:</p>
<div class="code-block"><pre>GET /api/v1/driver/notifications/?page=2&page_size=20

{
  "count": 85,
  "next": "/api/v1/driver/notifications/?page=3",
  "previous": "/api/v1/driver/notifications/?page=1",
  "results": [ ... ]
}</pre></div>

<h2>Filtering & Sorting</h2>
<table>
  <thead><tr><th>Pattern</th><th>Example</th><th>Description</th></tr></thead>
  <tbody>
    <tr><td>Query Params</td><td><code>?status=PENDING</code></td><td>Filter by field value</td></tr>
    <tr><td>Search</td><td><code>?search=brake</code></td><td>Text search across name/description</td></tr>
    <tr><td>Date Range</td><td><code>?date_from=2026-01-01&date_to=2026-03-31</code></td><td>Filter by date range</td></tr>
    <tr><td>Sort</td><td><code>?sort_by=rating</code></td><td>Sort results by field</td></tr>
    <tr><td>Geo</td><td><code>?lat=9.01&lng=38.75&radius_km=10</code></td><td>Geospatial proximity search</td></tr>
  </tbody>
</table>

<h2>Permissions Model</h2>
<table>
  <thead><tr><th>Badge</th><th>Meaning</th></tr></thead>
  <tbody>
    <tr><td><span class="perm-badge perm-public">Public</span></td><td>No authentication required</td></tr>
    <tr><td><span class="perm-badge perm-auth">Authenticated</span></td><td>Any logged-in user</td></tr>
    <tr><td><span class="perm-badge perm-driver">Driver</span></td><td>Only users with role=DRIVER</td></tr>
    <tr><td><span class="perm-badge perm-provider">Provider</span></td><td>Only users with role=SERVICE_PROVIDER and verified</td></tr>
  </tbody>
</table>

<h2>Idempotency</h2>
<p>Service request creation supports an <code class="inline-code">idempotency_key</code> field. Sending the same key twice will not create a duplicate request.</p>
'''))

# ════════════════════════════════════════════════════════════════
# ERRORS PAGE
# ════════════════════════════════════════════════════════════════
write_page("errors.html", page("Error Handling", "errors.html", '''
<div class="page-header">
  <h1><i data-lucide="alert-triangle" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-red);"></i> Error Handling</h1>
  <p class="subtitle">Comprehensive guide to handling API errors gracefully in your integration.</p>
</div>

<h2>Error Response Format</h2>
<div class="code-block"><pre>{
  "status": "error",
  "message": "Human-readable error description.",
  "error_code": "MACHINE_READABLE_CODE"
}</pre></div>

<h2>Error Codes Reference</h2>
<table>
  <thead><tr><th>Error Code</th><th>HTTP</th><th>Description</th><th>How to Handle</th></tr></thead>
  <tbody>
    <tr><td><code>VALIDATION_ERROR</code></td><td>400</td><td>Missing or invalid field</td><td>Check request body fields</td></tr>
    <tr><td><code>INVALID_CREDENTIALS</code></td><td>400</td><td>Wrong phone/password pair</td><td>Prompt user to re-enter</td></tr>
    <tr><td><code>INVALID_OTP</code></td><td>400</td><td>Wrong or expired OTP</td><td>Request new OTP</td></tr>
    <tr><td><code>PHONE_EXISTS</code></td><td>400</td><td>Phone number already registered</td><td>Direct to login</td></tr>
    <tr><td><code>NOT_VERIFIED</code></td><td>400</td><td>Account not verified</td><td>Complete OTP verification</td></tr>
    <tr><td><code>BAD_REQUEST</code></td><td>400</td><td>General bad request</td><td>Check request data</td></tr>
    <tr><td><code>UNAUTHORIZED</code></td><td>401</td><td>Missing/invalid token</td><td>Re-authenticate</td></tr>
    <tr><td><code>FORBIDDEN</code></td><td>403</td><td>Permission denied</td><td>Check user role</td></tr>
    <tr><td><code>NOT_FOUND</code></td><td>404</td><td>Resource not found</td><td>Verify ID/path</td></tr>
    <tr><td><code>CONFLICT</code></td><td>409</td><td>Duplicate resource</td><td>Resource already exists</td></tr>
    <tr><td><code>CANNOT_CANCEL_ONGOING</code></td><td>400</td><td>Can\'t cancel active request</td><td>Wait for completion</td></tr>
    <tr><td><code>REQUEST_NOT_COMPLETED</code></td><td>400</td><td>Trying to review non-completed job</td><td>Wait for status=COMPLETED</td></tr>
    <tr><td><code>REVIEW_ALREADY_EXISTS</code></td><td>409</td><td>Already reviewed this request</td><td>One review per request</td></tr>
    <tr><td><code>PROVIDER_OFFLINE</code></td><td>400</td><td>Provider not accepting requests</td><td>Choose another provider</td></tr>
    <tr><td><code>SUBSCRIPTION_EXPIRED</code></td><td>402</td><td>Provider subscription expired</td><td>Renew subscription</td></tr>
    <tr><td><code>INSUFFICIENT_STOCK</code></td><td>400</td><td>Not enough inventory</td><td>Reduce quantity</td></tr>
    <tr><td><code>INVALID_TRANSITION</code></td><td>400</td><td>Invalid status transition </td><td>Check state machine docs</td></tr>
    <tr><td><code>INVALID_PIN</code></td><td>401</td><td>Wrong technician PIN </td><td>Check PIN from provider</td></tr>
    <tr><td><code>SERVICE_UNAVAILABLE</code></td><td>503</td><td>AI or external service down</td><td>Retry later</td></tr>
  </tbody>
</table>

<h2>Debugging Tips</h2>
<div class="callout callout-tip"><span class="callout-icon"><i data-lucide="lightbulb" style="width:18px;height:18px;"></i></span><div>
  <p><strong>Always check:</strong> 1) Is the token valid? 2) Is the Content-Type set? 3) Are required fields present? 4) Are IDs valid?</p>
</div></div>
'''))

# ════════════════════════════════════════════════════════════════
# WORKFLOWS PAGE
# ════════════════════════════════════════════════════════════════
write_page("workflows.html", page("Workflows", "workflows.html", '''
<div class="page-header">
  <h1><i data-lucide="git-branch" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-primary);"></i> Integration Workflows</h1>
  <p class="subtitle">End-to-end flows for common integration scenarios.</p>
</div>

<h2>1. Driver Registration → First Service Request</h2>
<div class="steps">
  <div class="step"><h3>Register</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/driver/auth/register</code></p>
    <div class="code-block"><pre>{ "phone_number": "+251911223344", "full_name": "Abebe", "password": "Secure123!" }</pre></div>
    <p>Response includes <code>debug_code</code> (in dev) for OTP verification.</p>
  </div>
  <div class="step"><h3>Verify OTP</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/driver/auth/verify-otp</code></p>
    <div class="code-block"><pre>{ "phone_number": "+251911223344", "otp": "123456" }</pre></div>
  </div>
  <div class="step"><h3>Login</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/driver/auth/login</code></p>
    <div class="code-block"><pre>{ "phone_number": "+251911223344", "password": "Secure123!" }
// Save: token → access_token, refresh → refresh_token</pre></div>
  </div>
  <div class="step"><h3>Add Vehicle</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/driver/vehicles/</code></p>
    <div class="code-block"><pre>{ "make_id": 1, "model_id": 1, "year": 2020, "plate_number": "AA-12345" }</pre></div>
  </div>
  <div class="step"><h3>Find Nearby Providers</h3><p><span class="method-badge method-get">GET</span> <code>/api/v1/driver/providers/nearby?lat=9.01&lng=38.75&radius_km=10</code></p></div>
  <div class="step"><h3>Create Service Request</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/driver/requests/</code></p>
    <div class="code-block"><pre>{
  "provider_id": 5, "service_type_id": 1, "vehicle_id": 1,
  "description": "Flat tire", "is_scheduled": false,
  "location": { "lat": 9.01, "lng": 38.75, "address": "Bole Road" }
}</pre></div>
  </div>
  <div class="step"><h3>Track → Review</h3><p>Track with <code>GET /requests/{id}/tracking</code>, then review with <code>POST /requests/{id}/reviews</code></p></div>
</div>
<hr>

<h2>2. Provider Onboarding → First Job</h2>
<div class="steps">
  <div class="step"><h3>Register Provider</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/auth/register</code></p></div>
  <div class="step"><h3>Set Business Details</h3><p><span class="method-badge method-put">PUT</span> <code>/api/v1/provider/onboarding/business</code></p></div>
  <div class="step"><h3>Set Location</h3><p><span class="method-badge method-put">PUT</span> <code>/api/v1/provider/onboarding/location</code></p></div>
  <div class="step"><h3>Submit Verification Docs</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/onboarding/submit-verification</code></p></div>
  <div class="step"><h3>Go Online</h3><p><span class="method-badge method-patch">PATCH</span> <code>/api/v1/provider/profile/availability</code> → <code>{"is_online": true}</code></p></div>
  <div class="step"><h3>Accept Job</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/jobs/{id}/accept</code></p></div>
  <div class="step"><h3>Update Status → Finalize</h3><p><span class="method-badge method-patch">PATCH</span> status through EN_ROUTE → ARRIVED → IN_PROGRESS, then <span class="method-badge method-post">POST</span> <code>/jobs/{id}/finalize</code></p></div>
</div>
<hr>

<h2>3. Job Lifecycle (State Machine)</h2>
<div class="code-block"><pre>PENDING → ACCEPTED → EN_ROUTE → ARRIVED → IN_PROGRESS → COMPLETED
    ↓         ↓                    ↓
  REJECTED  CANCELLED           DIAGNOSING 
                                   ↓
                              QUOTE_PENDING 
                                   ↓
                              QUOTE_ACCEPTED 
                                   ↓
                              IN_PROGRESS → COMPLETED</pre></div>
<table>
  <thead><tr><th>Transition</th><th>Who</th><th>Endpoint</th></tr></thead>
  <tbody>
    <tr><td>PENDING → ACCEPTED</td><td>Provider</td><td>POST /jobs/{id}/accept</td></tr>
    <tr><td>PENDING → REJECTED</td><td>Provider</td><td>POST /jobs/{id}/reject</td></tr>
    <tr><td>PENDING → CANCELLED</td><td>Driver</td><td>PATCH /requests/{id}/cancel</td></tr>
    <tr><td>ACCEPTED → EN_ROUTE</td><td>Provider</td><td>PATCH /jobs/{id}/status</td></tr>
    <tr><td>EN_ROUTE → ARRIVED</td><td>Provider</td><td>PATCH /jobs/{id}/status</td></tr>
    <tr><td>ARRIVED → IN_PROGRESS</td><td>Provider/Tech</td><td>PATCH /jobs/{id}/status</td></tr>
    <tr><td style="background:rgba(74,222,128,0.08);">ARRIVED → DIAGNOSING 🆕</td><td>Technician</td><td>PATCH /tech/jobs/{id}/status</td></tr>
    <tr><td style="background:rgba(74,222,128,0.08);">DIAGNOSING → QUOTE_PENDING 🆕</td><td>System</td><td>POST /quotes/{id}/submit</td></tr>
    <tr><td style="background:rgba(74,222,128,0.08);">QUOTE_PENDING → QUOTE_ACCEPTED 🆕</td><td>Driver</td><td>POST /quotes/{id}/approve</td></tr>
    <tr><td style="background:rgba(74,222,128,0.08);">QUOTE_ACCEPTED → IN_PROGRESS 🆕</td><td>Technician</td><td>PATCH /tech/jobs/{id}/status</td></tr>
    <tr><td>IN_PROGRESS → COMPLETED</td><td>Provider</td><td>POST /jobs/{id}/finalize</td></tr>
  </tbody>
</table>
<hr>

<h2>4. Quote Lifecycle 🆕</h2>
<div class="steps">
  <div class="step"><h3>Technician Diagnoses</h3><p><span class="method-badge method-patch">PATCH</span> <code>/api/v1/provider/tech/jobs/{id}/status</code> → <code>{"status": "DIAGNOSING"}</code></p></div>
  <div class="step"><h3>Create Quote</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/jobs/{id}/quotes</code></p></div>
  <div class="step"><h3>Add Items</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/quotes/{id}/items</code> — add parts and labor</p></div>
  <div class="step"><h3>Submit to Driver</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/quotes/{id}/submit</code> — driver gets push notification</p></div>
  <div class="step"><h3>Driver Approves</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/quotes/{id}/approve</code> — inventory auto-deducted</p></div>
  <div class="step"><h3>Resume Work</h3><p><span class="method-badge method-patch">PATCH</span> <code>/api/v1/provider/tech/jobs/{id}/status</code> → <code>{"status": "IN_PROGRESS"}</code></p></div>
  <div class="step"><h3>Finalize</h3><p><span class="method-badge method-post">POST</span> <code>/api/v1/provider/jobs/{id}/finalize</code></p></div>
</div>
'''))

# ════════════════════════════════════════════════════════════════
# POSTMAN PAGE
# ════════════════════════════════════════════════════════════════
write_page("postman.html", page("Postman Collection", "postman.html", '''
<div class="page-header">
  <h1><i data-lucide="send" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-orange);"></i> Postman Collection</h1>
  <p class="subtitle">Pre-built collection with 137 requests covering all API endpoints with valid, invalid, and edge-case variations.</p>
</div>

<h2>Import Collection</h2>
<div class="steps">
  <div class="step"><h3>Download Files</h3><p>Get <code>RoadHero_API.postman_collection.json</code> and <code>RoadHero_API.postman_environment.json</code> from the <code>postman/</code> directory.</p></div>
  <div class="step"><h3>Import into Postman</h3><p>Open Postman → <strong>Import</strong> → Drag both JSON files.</p></div>
  <div class="step"><h3>Set Environment</h3><p>Select <strong>"RoadHero Local"</strong> from the environment dropdown (top-right).</p></div>
</div>

<h2>Environment Variables</h2>
<table>
  <thead><tr><th>Variable</th><th>Description</th><th>Auto-populated?</th></tr></thead>
  <tbody>
    <tr><td><code>base_url</code></td><td>API base URL</td><td>Default: https://roadhero.online</td></tr>
    <tr><td><code>access_token</code></td><td>Driver JWT token</td><td>Manual — from login response</td></tr>
    <tr><td><code>provider_access_token</code></td><td>Provider JWT token</td><td>Manual — from provider login</td></tr>
    <tr><td><code>refresh_token</code></td><td>Driver refresh token</td><td>Manual — from login</td></tr>
    <tr><td><code>vehicle_id</code></td><td>Vehicle ID</td><td>After creating vehicle</td></tr>
    <tr><td><code>provider_id</code></td><td>Provider user ID</td><td>After registering provider</td></tr>
    <tr><td><code>request_id</code></td><td>Service request ID</td><td>After creating request</td></tr>
    <tr><td><code>job_id</code></td><td>Job ID (=request_id)</td><td>After creating request</td></tr>
    <tr><td><code>technician_id</code></td><td>Technician ID</td><td>After adding technician</td></tr>
    <tr><td><code>service_id</code></td><td>Custom service ID</td><td>After adding service</td></tr>
    <tr><td><code>part_id</code></td><td>Spare part ID</td><td>After adding inventory</td></tr>
  </tbody>
</table>

<h2>Collection Structure</h2>
<div class="code-block"><pre>🚗 Driver App (72 requests)
├── Meta & Reference Data ─── 3 requests
├── Authentication ─────────── 15 requests (valid + invalid + edge cases)
├── Profile & Settings ─────── 9 requests
├── Vehicles ───────────────── 7 requests
├── Provider Discovery ─────── 8 requests
├── Service Requests ──────── 14 requests
├── AI Diagnostics ─────────── 3 requests
├── Favorites ──────────────── 5 requests
├── Notifications ──────────── 4 requests
└── Utilities ──────────────── 2 requests

🔧 Provider Web App (65 requests)
├── Authentication ──────────── 6 requests
├── Onboarding ─────────────── 3 requests
├── Dashboard ──────────────── 2 requests
├── Profile & Availability ── 5 requests
├── Service Catalog ────────── 5 requests
├── Technician Management ──── 5 requests
├── Inventory ──────────────── 8 requests
├── Job Queue ──────────────── 12 requests
├── In-Job Messaging ───────── 4 requests
├── Revenue ────────────────── 7 requests
├── Subscriptions ──────────── 4 requests
├── Reviews ────────────────── 3 requests
├── Notifications ──────────── 1 request
└── Utilities ──────────────── 2 requests</pre></div>
'''))

print("\n📄 Main pages generated.")
print("   Now run: python api-doc/generate_docs_endpoints.py")
