#!/usr/bin/env python3
"""New endpoint sections to append to generate_docs_endpoints.py output."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_docs import page, endpoint_block, write_page

R = "../"

def ep(eid, method, url, desc, perms, headers=None, params=None, body=None, fields=None, success="", error=""):
    return endpoint_block(eid, method, url, desc, perms, headers or [], params or [], body, fields or [], success, error)

AUTH_H = [("Authorization", "Bearer {access_token}", True), ("Content-Type", "application/json", True)]
PROV_H = [("Authorization", "Bearer {provider_access_token}", True), ("Content-Type", "application/json", True)]

print("🔨 Building NEW endpoint pages...\n")

# ════════════════════════════════════════════════════════════════
# DRIVER SUPPORT & DISPUTES
# ════════════════════════════════════════════════════════════════
write_page("driver-support.html", page("Driver Support & Disputes", "endpoints/driver-support.html", '''
<div class="page-header"><h1><i data-lucide="message-square" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-green);"></i> Support & Disputes</h1>
<p class="subtitle">Open support threads, send messages, and file disputes with providers.</p></div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Thread Types:</strong> <code>SUPPORT</code> (general help) or <code>DISPUTE</code> (payment/service dispute). Both parties receive push notifications.</p>
</div></div>

<h2>Support Threads</h2>
''' + ep("drv-thread-list", "GET", "/api/v1/driver/support/threads", "List driver's support/dispute threads.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    params=[("status","string","Filter: OPEN, RESOLVED, CLOSED",False)],
    success='''{ "status": "success", "data": [
  {
    "id": 1, "thread_type": "SUPPORT", "status": "OPEN",
    "subject": "Late arrival complaint",
    "other_party": { "id": 5, "name": "Haile Auto", "role": "SERVICE_PROVIDER" },
    "related_job_id": 42,
    "last_message": "We apologize for the delay...",
    "last_message_at": "2026-04-17T10:30:00Z",
    "created_at": "2026-04-17T09:00:00Z"
  }
] }''')
+ ep("drv-thread-create", "POST", "/api/v1/driver/support/threads", "Open a new support or dispute thread.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"participant_id":5,"thread_type":"SUPPORT","subject":"Late arrival","related_job_id":42,"message":"The technician arrived 30 minutes late."},
    fields=[("participant_id","integer","Provider user ID",True),("thread_type","string","SUPPORT or DISPUTE",False),("subject","string","Thread subject",False),("related_job_id","integer","Related service request ID",False),("message","string","Initial message text",False)],
    success='{ "status": "success", "message": "Thread created.", "data": { "thread_id": 1 } }',
    error='{ "status": "error", "message": "Participant not found.", "error_code": "NOT_FOUND" }')

+ '<h2>Messages</h2>'
+ ep("drv-msg-list", "GET", "/api/v1/driver/support/threads/{thread_id}/messages", "Get all messages in a thread.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    success='''{ "status": "success", "data": {
  "thread_id": 1, "thread_type": "SUPPORT", "status": "OPEN", "subject": "Late arrival",
  "messages": [
    { "id": 1, "sender": { "id": 10, "name": "Abebe", "role": "DRIVER" }, "content": "The technician arrived late.", "attachment_url": "", "created_at": "2026-04-17T09:00:00Z" },
    { "id": 2, "sender": { "id": 5, "name": "Haile", "role": "SERVICE_PROVIDER" }, "content": "We apologize.", "attachment_url": "", "created_at": "2026-04-17T10:30:00Z" }
  ]
} }''',
    error='{ "status": "error", "message": "Access denied.", "error_code": "FORBIDDEN" }')
+ ep("drv-msg-send", "POST", "/api/v1/driver/support/threads/{thread_id}/messages", "Send a message in a thread.", ["Authenticated", "Driver"],
    headers=AUTH_H,
    body={"content":"Can you explain why the delay happened?","attachment_url":""},
    fields=[("content","string","Message text (required, non-empty)",True),("attachment_url","string","Optional file URL from upload endpoint",False)],
    success='{ "status": "success", "message": "Message sent.", "data": { "message_id": 3 } }',
    error='{ "status": "error", "message": "Thread is closed.", "error_code": "BAD_REQUEST" }'),
R), True)

# ════════════════════════════════════════════════════════════════
# PROVIDER SUPPORT & DISPUTES
# ════════════════════════════════════════════════════════════════
write_page("provider-support.html", page("Provider Support & Disputes", "endpoints/provider-support.html", '''
<div class="page-header"><h1><i data-lucide="message-square" style="width:32px;height:32px;vertical-align:text-bottom;margin-right:8px;color:var(--accent-blue);"></i> Support & Disputes</h1>
<p class="subtitle">Manage support threads, respond to driver disputes, and resolve issues.</p></div>

<div class="callout callout-info"><span class="callout-icon"><i data-lucide="info" style="width:18px;height:18px;"></i></span><div>
<p><strong>Thread Status Flow:</strong> OPEN → RESOLVED → CLOSED. Providers can resolve threads they participate in.</p>
</div></div>

<h2>Support Threads</h2>
''' + ep("prov-thread-list", "GET", "/api/v1/provider/support/threads", "List provider's support/dispute threads.", ["Authenticated", "Provider"],
    headers=PROV_H,
    params=[("status","string","Filter: OPEN, RESOLVED, CLOSED",False)],
    success='''{ "status": "success", "data": [
  {
    "id": 1, "thread_type": "DISPUTE", "status": "OPEN",
    "subject": "Overcharged for service",
    "other_party": { "id": 10, "name": "Abebe K.", "role": "DRIVER" },
    "related_job_id": 42,
    "last_message": "I was charged 5000 but...",
    "last_message_at": "2026-04-17T10:30:00Z",
    "created_at": "2026-04-17T09:00:00Z"
  }
] }''')
+ ep("prov-thread-create", "POST", "/api/v1/provider/support/threads", "Open a new support thread.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"participant_id":10,"thread_type":"SUPPORT","subject":"Follow-up on repair","related_job_id":42,"message":"We wanted to check if everything is working."},
    fields=[("participant_id","integer","Driver user ID",True),("thread_type","string","SUPPORT or DISPUTE",False),("subject","string","Thread subject",False),("related_job_id","integer","Related service request ID",False),("message","string","Initial message text",False)],
    success='{ "status": "success", "message": "Thread created.", "data": { "thread_id": 2 } }')

+ '<h2>Messages</h2>'
+ ep("prov-msg-list", "GET", "/api/v1/provider/support/threads/{thread_id}/messages", "Get all messages in a thread.", ["Authenticated", "Provider"],
    headers=PROV_H,
    success='''{ "status": "success", "data": {
  "thread_id": 1, "thread_type": "DISPUTE", "status": "OPEN", "subject": "Overcharged",
  "messages": [
    { "id": 1, "sender": { "id": 10, "name": "Abebe", "role": "DRIVER" }, "content": "I was overcharged.", "attachment_url": "", "created_at": "..." },
    { "id": 2, "sender": { "id": 5, "name": "Haile", "role": "SERVICE_PROVIDER" }, "content": "Let me check.", "attachment_url": "", "created_at": "..." }
  ]
} }''')
+ ep("prov-msg-send", "POST", "/api/v1/provider/support/threads/{thread_id}/messages", "Send a message in a thread.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"content":"I've reviewed the receipt and will issue a partial refund.","attachment_url":""},
    fields=[("content","string","Message text (required)",True),("attachment_url","string","Optional file URL",False)],
    success='{ "status": "success", "message": "Message sent.", "data": { "message_id": 3 } }')

+ '<h2>Resolution</h2>'
+ ep("prov-thread-resolve", "PATCH", "/api/v1/provider/support/threads/{thread_id}/resolve", "Resolve a support or dispute thread.", ["Authenticated", "Provider"],
    headers=PROV_H,
    body={"resolution_note":"Issue resolved. Partial refund issued."},
    fields=[("resolution_note","string","Resolution summary",False)],
    success='{ "status": "success", "message": "Thread resolved." }',
    error='{ "status": "error", "message": "Thread already closed.", "error_code": "BAD_REQUEST" }'),
R), True)

print("  ✅ New endpoint pages complete\n")
