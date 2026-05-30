#!/usr/bin/env python3
"""Generate New Enhancement endpoint documentation HTML pages."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_docs import page, endpoint_block, write_page

R = "../"  # root path from endpoints/

def ep(eid, method, url, desc, perms, headers=None, params=None, body=None, fields=None, success="", error=""):
    return endpoint_block(eid, method, url, desc, perms, headers or [], params or [], body, fields or [], success, error)

AUTH_H = [("Authorization", "Bearer {access_token}", True), ("Content-Type", "application/json", True)]
PROV_H = [("Authorization", "Bearer {provider_access_token}", True), ("Content-Type", "application/json", True)]
TECH_H = [("Authorization", "Bearer {technician_access_token}", True), ("Content-Type", "application/json", True)]

print("🔨 Building New Enhancement endpoint pages...\n")

# ════════════════════════════════════════════════════════════════
# NEW: TECHNICIAN AUTH
# ════════════════════════════════════════════════════════════════
write_page("tech-auth.html", page("Technician Auth", "endpoints/tech-auth.html", '''
<div class="page-header"><h1><i data-lucide="key-round" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Technician Authentication</h1>
<p class="subtitle">PIN-based authentication for technician sub-accounts. Providers create technician accounts which auto-generate a 6-digit PIN.</p></div>

<div class="callout callout-warning"><span class="callout-icon"><i data-lucide="alert-triangle" style="width:18px;height:18px;"></i></span><div>
<p><strong>New Enhancement:</strong> Technicians are a new user role. The <code>initial_pin</code> is returned <strong>only once</strong> during creation. The provider must securely relay this PIN to the technician.</p>
</div></div>

<h2>Create Technician (Auto-provisions User + PIN)</h2>
''' + ep("create-tech", "POST", "/api/v1/provider/technicians/", "Create a technician. Auto-creates a User with role=TECHNICIAN and generates a cryptographic 6-digit PIN.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"full_name":"Mike Smith","phone_number":"+251911888999","skills":["Jumpstart","Oil Change"]},
    fields=[("full_name","string","Technician's full name",True),("phone_number","string","Phone number (must be unique across all users)",True),("skills","array","List of skill strings",False)],
    success='{ "status": "success", "data": { "id": 15, "user_id": 142, "full_name": "Mike Smith", "phone_number": "+251911888999", "skills": ["Jumpstart", "Oil Change"], "initial_pin": "184920" } }',
    error='{ "status": "error", "message": "A user with this phone number already exists.", "error_code": "PHONE_EXISTS" }')

+ '<h2>Technician Login (PIN-based)</h2>'
+ ep("tech-login", "POST", "/api/v1/provider/auth/tech/login", "Authenticate a technician using phone number and 6-digit PIN. Returns JWT access and refresh tokens.", [],
    headers=[("Content-Type", "application/json", True)],
    body={"phone_number":"+251911888999","pin":"184920"},
    fields=[("phone_number","string","Technician's phone number",True),("pin","string","6-digit PIN from initial creation",True)],
    success='{ "status": "success", "data": { "access": "eyJhbGciOiJIUzI1NiJ9...", "refresh": "eyJhbGciOiJIUzI1NiJ9..." } }',
    error='{ "status": "error", "message": "Invalid PIN or phone number.", "error_code": "INVALID_CREDENTIALS" }')

+ '''<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Token Usage:</strong> The returned JWT tokens work exactly like driver/provider tokens. Use <code>Authorization: Bearer {access_token}</code> for all technician endpoints. Tokens can be refreshed via <code>POST /api/v1/driver/auth/token/refresh/</code>.</p>
</div></div>''',
R), True)


# ════════════════════════════════════════════════════════════════
# NEW: QUOTE ENGINE
# ════════════════════════════════════════════════════════════════
write_page("quote-engine.html", page("Quote Engine", "endpoints/quote-engine.html", '''
<div class="page-header"><h1><i data-lucide="receipt" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Quote Engine</h1>
<p class="subtitle">Create itemized service quotes with parts and labor, submit for driver approval, and auto-deduct inventory on acceptance.</p></div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Quote Lifecycle:</strong> <code>DRAFT</code> → <code>SENT</code> → <code>APPROVED</code> / <code>REJECTED</code> / <code>REVISED</code></p>
<p><strong>Side Effects:</strong> When a quote is submitted, the ServiceRequest status changes to <code>QUOTE_PENDING</code>. On approval, it changes to <code>QUOTE_ACCEPTED</code> and linked spare parts are atomically deducted from inventory.</p>
</div></div>

<h2>Create Quote</h2>
''' + ep("create-quote", "POST", "/api/v1/provider/jobs/{job_id}/quotes", "Create a new service quote for a job. Requires the job to be in ARRIVED or DIAGNOSING status.", ["Authenticated", "Provider", "Technician"],
    headers=PROV_H,
    body={"notes":"Engine oil depleted. Full replacement needed."},
    fields=[("notes","string","Diagnostic notes or description of work needed",False)],
    success='{ "status": "success", "data": { "id": 1, "status": "DRAFT", "job_id": 105, "provider_id": 5, "technician_id": 15, "notes": "Engine oil depleted.", "total_amount": "0.00", "items": [], "created_at": "2026-04-29T10:00:00Z" } }',
    error='{ "status": "error", "message": "Job is not in a quotable state.", "error_code": "INVALID_TRANSITION" }')

+ '<h2>Get Quote Detail</h2>'
+ ep("quote-detail", "GET", "/api/v1/provider/quotes/{quote_id}", "Retrieve a quote with all its line items.", ["Authenticated", "Provider", "Technician"],
    headers=PROV_H,
    success='{ "status": "success", "data": { "id": 1, "status": "DRAFT", "job_id": 105, "notes": "Engine oil depleted.", "total_amount": "750.00", "items": [ { "id": 1, "item_type": "PART", "description": "5W-30 Motor Oil", "quantity": 2, "unit_price": "250.00", "line_total": "500.00", "spare_part_id": 14 }, { "id": 2, "item_type": "LABOR", "description": "Oil change labor", "quantity": 1, "unit_price": "250.00", "line_total": "250.00", "spare_part_id": null } ] } }')

+ '<h2>Add Line Item</h2>'
+ ep("add-item", "POST", "/api/v1/provider/quotes/{quote_id}/items", "Add a part or labor line item to a DRAFT quote. Optionally link to inventory for auto-deduction.", ["Authenticated", "Provider", "Technician"],
    headers=PROV_H,
    body={"item_type":"PART","description":"5W-30 Motor Oil","quantity":2,"unit_price":"250.00","spare_part_id":14},
    fields=[("item_type","string","PART or LABOR",True),("description","string","Description of the item or service",True),("quantity","integer","Quantity (must be > 0)",True),("unit_price","string","Price per unit (decimal string)",True),("spare_part_id","integer","Optional: links to inventory.SparePart for auto-deduction",False)],
    success='{ "status": "success", "data": { "id": 5, "item_type": "PART", "description": "5W-30 Motor Oil", "quantity": 2, "unit_price": "250.00", "line_total": "500.00", "spare_part_id": 14 } }',
    error='{ "status": "error", "message": "Quote is not in DRAFT status.", "error_code": "BAD_REQUEST" }')

+ '<h2>Remove Line Item</h2>'
+ ep("remove-item", "DELETE", "/api/v1/provider/quotes/{quote_id}/items/{item_id}", "Remove a line item from a DRAFT quote.", ["Authenticated", "Provider", "Technician"],
    headers=PROV_H,
    success='{ "status": "success", "message": "Item removed." }',
    error='{ "status": "error", "message": "Quote is not in DRAFT status.", "error_code": "BAD_REQUEST" }')

+ '<h2>Submit Quote to Driver</h2>'
+ ep("submit-quote", "POST", "/api/v1/provider/quotes/{quote_id}/submit", "Submit a DRAFT quote to the driver for approval. Changes quote status to SENT and job status to QUOTE_PENDING. Triggers push notification to driver.", ["Authenticated", "Provider", "Technician"],
    headers=PROV_H,
    success='{ "status": "success", "message": "Quote sent to driver for approval." }',
    error='{ "status": "error", "message": "Quote must have at least one item.", "error_code": "BAD_REQUEST" }')

+ '<h2>Driver Approves Quote</h2>'
+ ep("approve-quote", "POST", "/api/v1/provider/quotes/{quote_id}/approve", "Driver approves a SENT quote. Triggers inventory deduction for linked spare parts and changes job status to QUOTE_ACCEPTED.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='{ "status": "success", "message": "Quote approved. Inventory updated." }',
    error='{ "status": "error", "message": "Insufficient stock for Brake Pads (need 2, have 1).", "error_code": "INSUFFICIENT_STOCK" }')

+ '<h2>Driver Rejects Quote</h2>'
+ ep("reject-quote", "POST", "/api/v1/provider/quotes/{quote_id}/reject", "Driver rejects a SENT quote. The provider/technician can revise and resubmit.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"rejection_reason":"Too expensive, will look for alternatives."},
    fields=[("rejection_reason","string","Reason for rejection (shown to provider)",False)],
    success='{ "status": "success", "message": "Quote rejected." }'),
R), True)


# ════════════════════════════════════════════════════════════════
# NEW: TECHNICIAN APP
# ════════════════════════════════════════════════════════════════
write_page("tech-app.html", page("Technician App", "endpoints/tech-app.html", '''
<div class="page-header"><h1><i data-lucide="hard-hat" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Technician App Endpoints</h1>
<p class="subtitle">Endpoints for the technician mobile sub-app. View assigned jobs, update statuses, and manage job history.</p></div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Auth Required:</strong> All endpoints require a Technician JWT from <code>POST /api/v1/provider/auth/tech/login</code>.</p>
<p><strong>Status Transitions (Tech):</strong> <code>ARRIVED → DIAGNOSING → QUOTE_PENDING → QUOTE_ACCEPTED → IN_PROGRESS → COMPLETED</code></p>
</div></div>

<h2>Technician Profile</h2>
''' + ep("tech-profile", "GET", "/api/v1/provider/tech/profile", "Get the authenticated technician's profile, skills, and parent provider info.", ["Authenticated", "Technician"],
    headers=TECH_H,
    success='{ "status": "success", "data": { "id": 15, "user_id": 142, "full_name": "Mike Smith", "phone_number": "+251911888999", "skills": ["Jumpstart", "Oil Change"], "provider": { "id": 5, "business_name": "Haile Auto", "is_online": true } } }')

+ '<h2>Active Job Queue</h2>'
+ ep("tech-jobs", "GET", "/api/v1/provider/tech/jobs", "List active jobs for the technician's provider. Shows jobs in non-terminal statuses.", ["Authenticated", "Technician"],
    headers=TECH_H,
    params=[("status","string","Filter by status (e.g. ARRIVED, IN_PROGRESS)",False)],
    success='{ "status": "success", "data": [ { "id": 42, "status": "ARRIVED", "service_type": "Oil Change", "driver": { "id": 10, "name": "Abebe K.", "phone": "+251911..." }, "vehicle": { "make": "Toyota", "model": "Corolla", "year": 2020, "plate": "AA-12345" }, "incident_location": { "lat": 9.019, "lng": 38.752, "address": "Bole Road" }, "created_at": "2026-04-29T08:00:00Z" } ] }')

+ '<h2>Update Job Status</h2>'
+ ep("tech-status", "PATCH", "/api/v1/provider/tech/jobs/{job_id}/status", "Advance the job through the V2 state machine. Triggers push notification to the driver on each transition.", ["Authenticated", "Technician"],
    headers=TECH_H,
    body={"status":"DIAGNOSING"},
    fields=[("status","string","New status. Valid values depend on current status (see transition table below).",True)],
    success='{ "status": "success", "message": "Status updated to DIAGNOSING." }',
    error='{ "status": "error", "message": "Cannot transition from ARRIVED to COMPLETED.", "error_code": "INVALID_TRANSITION" }')

+ '''<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Status Transition Table:</strong></p>
<table>
<thead><tr><th>Current Status</th><th>Valid Next Statuses</th></tr></thead>
<tbody>
<tr><td><code>ARRIVED</code></td><td><code>IN_PROGRESS</code>, <code>DIAGNOSING</code></td></tr>
<tr><td><code>DIAGNOSING</code></td><td><code>QUOTE_PENDING</code> (via quote submit)</td></tr>
<tr><td><code>QUOTE_ACCEPTED</code></td><td><code>IN_PROGRESS</code></td></tr>
<tr><td><code>IN_PROGRESS</code></td><td><code>COMPLETED</code></td></tr>
</tbody>
</table>
</div></div>'''

+ '<h2>Job History</h2>'
+ ep("tech-history", "GET", "/api/v1/provider/tech/jobs/history", "List completed/cancelled jobs for the technician's provider. Paginated.", ["Authenticated", "Technician"],
    headers=TECH_H,
    params=[("page","integer","Page number (default: 1)",False),("page_size","integer","Items per page (default: 20)",False)],
    success='{ "status": "success", "data": { "count": 45, "next": "?page=2", "previous": null, "results": [ { "id": 38, "status": "COMPLETED", "service_type": "Tire Change", "driver": { "name": "Abebe" }, "completed_at": "2026-04-28T16:30:00Z", "final_price": "1500.00" } ] } }'),
R), True)


# ════════════════════════════════════════════════════════════════
# NEW: ANALYTICS
# ════════════════════════════════════════════════════════════════
write_page("analytics.html", page("Analytics", "endpoints/analytics.html", '''
<div class="page-header"><h1><i data-lucide="bar-chart-3" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Advanced Analytics</h1>
<p class="subtitle">Revenue breakdowns, top-selling spare parts, and technician performance KPIs for provider business intelligence.</p></div>

<h2>Revenue Breakdown</h2>
''' + ep("revenue-breakdown", "GET", "/api/v1/provider/analytics/revenue", "Get revenue breakdown by payment method and daily trends. Filterable by time period.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("period","string","Time period: 7d, 30d, 90d, 1y (default: 30d)",False)],
    success='{ "status": "success", "data": { "total_revenue": "154000.00", "by_method": [ { "method": "CASH", "total": "54000.00" }, { "method": "CHAPA", "total": "100000.00" } ], "daily_trend": [ { "date": "2026-04-28", "amount": "4500.00" }, { "date": "2026-04-29", "amount": "3200.00" } ] } }')

+ '<h2>Top Selling Spare Parts</h2>'
+ ep("top-parts", "GET", "/api/v1/provider/analytics/top-parts", "Get the most frequently sold spare parts via the quote engine, ranked by quantity sold.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("limit","integer","Number of results (default: 10)",False)],
    success='{ "status": "success", "data": [ { "part_name": "Brake Pads", "part_number": "BP-2024", "times_sold": 45, "total_quantity": 90, "revenue_generated": "15750.00" }, { "part_name": "Oil Filter", "part_number": "OF-100", "times_sold": 38, "total_quantity": 38, "revenue_generated": "3800.00" } ] }')

+ '<h2>Technician Performance</h2>'
+ ep("tech-performance", "GET", "/api/v1/provider/analytics/technicians", "Get performance metrics for all technicians under the provider.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='{ "status": "success", "data": [ { "technician_id": 15, "name": "Mike Smith", "jobs_completed": 28, "jobs_in_progress": 2, "quotes_sent": 25, "quotes_approved": 22, "approval_rate": "88.0%", "total_revenue": "85000.00", "avg_completion_hours": 2.3 } ] }'),
R), True)


print("  ✅ New Enhancement endpoint pages complete\n")
