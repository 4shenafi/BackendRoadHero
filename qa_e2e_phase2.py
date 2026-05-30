"""
RoadHero Deep E2E Test - Phase 2: Provider + Technician + Full Lifecycle
"""
import requests
import json

BASE = "http://localhost:8000"

DT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc4ODQxOTA0LCJpYXQiOjE3Nzg4NDEwMDQsImp0aSI6IjhkY2RlNjliMjljNTRjODY4MDhhM2RhZWUxNTE2ODhkIiwidXNlcl9pZCI6IjgifQ.50WHwjEjVqU3TjBBLw5IJrz-Z3mqO67Q-Sa38ExmAtY"
PT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc4ODQyMjQxLCJpYXQiOjE3Nzg4NDEzNDEsImp0aSI6ImFmZTI3ZTU0MDM2NjQ2YzBiMzhjYjI3MDU4NDMyYjQ3IiwidXNlcl9pZCI6IjkifQ.CQa2K0aZsTH2RVr3eBuXb582Z4SR06CRKWggIzvHQnk"

R = []

def t(name, method, path, tk=None, data=None):
    h = {"Content-Type": "application/json"}
    if tk:
        h["Authorization"] = "Bearer " + tk
    try:
        if method == "GET":
            r = requests.get(BASE + path, headers=h, timeout=10)
        elif method == "POST":
            r = requests.post(BASE + path, headers=h, json=data or {}, timeout=10)
        elif method == "PATCH":
            r = requests.patch(BASE + path, headers=h, json=data or {}, timeout=10)
        elif method == "PUT":
            r = requests.put(BASE + path, headers=h, json=data or {}, timeout=10)
        elif method == "DELETE":
            r = requests.delete(BASE + path, headers=h, timeout=10)
        try:
            b = r.json()
        except:
            b = r.text[:200]
        icon = "P" if 200 <= r.status_code < 300 else "F" if r.status_code >= 500 else "W"
        R.append((icon, r.status_code, name))
        print("[{}][{}] {}".format(icon, r.status_code, name))
        if r.status_code >= 400:
            print("  " + json.dumps(b)[:300])
        return r.status_code, b
    except Exception as e:
        R.append(("E", 0, name))
        print("[E] {}: {}".format(name, e))
        return 0, {}


def gd(b, *keys):
    for k in keys:
        if isinstance(b, dict):
            b = b.get(k)
        else:
            return None
    return b


print("=" * 60)
print("PHASE 2: PROVIDER + TECHNICIAN + LIFECYCLE")
print("=" * 60)

# ========== PROVIDER DASHBOARD ==========
print("\n=== DASHBOARD ===")
_, b = t("P:Dashboard", "GET", "/api/v1/provider/dashboard/metrics", tk=PT)
if isinstance(b, dict):
    d = gd(b, "data")
    if isinstance(d, dict):
        print("  keys={}".format(list(d.keys())))

# ========== JOBS ==========
print("\n=== JOBS ===")
_, b = t("P:ListJobs", "GET", "/api/v1/provider/jobs/", tk=PT)
jobs = gd(b, "data") or gd(b, "results") or []
if isinstance(jobs, list):
    print("  jobs_count={}".format(len(jobs)))
    for j in jobs[:3]:
        if isinstance(j, dict):
            print("    id={} status={} driver={}".format(
                j.get("id"), j.get("status") or j.get("request_stage"), j.get("driver_name", "?")))

# Accept first pending job if available
job_id = None
if jobs and isinstance(jobs, list):
    for j in jobs:
        if isinstance(j, dict):
            st = j.get("status", "") or j.get("request_stage", "")
            if st.upper() in ("PENDING", "BROADCAST", "SEARCHING"):
                job_id = j.get("id")
                break
    if not job_id:
        job_id = jobs[0].get("id") if isinstance(jobs[0], dict) else None

if job_id:
    print("  working_with_job={}".format(job_id))
    t("P:AcceptJob", "POST", "/api/v1/provider/jobs/{}/accept".format(job_id), tk=PT)

    # Update status through lifecycle
    t("P:Status->EN_ROUTE", "PATCH", "/api/v1/provider/jobs/{}/status".format(job_id), tk=PT,
      data={"status": "EN_ROUTE"})
    t("P:JobMessages", "GET", "/api/v1/provider/jobs/{}/messages".format(job_id), tk=PT)

    # Create quote
    _, qb = t("P:CreateQuote", "POST", "/api/v1/provider/jobs/{}/quotes".format(job_id), tk=PT, data={
        "notes": "Standard tow + diagnostic"
    })
    qid = gd(qb, "data", "id") or gd(qb, "id")
    print("  quote_id={}".format(qid))

    if qid:
        t("P:AddItem1", "POST", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT, data={
            "description": "Towing fee (base)", "unit_price": 500, "quantity": 1
        })
        t("P:AddItem2", "POST", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT, data={
            "description": "Diagnostic check", "unit_price": 300, "quantity": 1
        })
        t("P:AddItem3", "POST", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT, data={
            "description": "Emergency surcharge (night)", "unit_price": 200, "quantity": 1
        })
        _, qdetail = t("P:GetQuote", "GET", "/api/v1/provider/quotes/{}".format(qid), tk=PT)
        _, items = t("P:ListItems", "GET", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT)
        items_list = gd(items, "data") or gd(items, "results") or []
        print("  items_count={}".format(len(items_list) if isinstance(items_list, list) else 0))

        # Edit an item
        if items_list and isinstance(items_list, list):
            item_id = items_list[0].get("id") if isinstance(items_list[0], dict) else None
            if item_id:
                t("P:EditItem", "PATCH", "/api/v1/provider/quotes/{}/items/{}".format(qid, item_id), tk=PT,
                  data={"unit_price": 550})
                t("P:DeleteItem", "DELETE", "/api/v1/provider/quotes/{}/items/{}".format(qid, item_id), tk=PT)

        t("P:SubmitQuote", "POST", "/api/v1/provider/quotes/{}/submit".format(qid), tk=PT)

        # Driver sees/approves quote
        _, rd = t("D:ReqDetail(w/quote)", "GET", "/api/v1/driver/requests/{}".format(job_id), tk=DT)
        t("D:ApproveQuote", "POST", "/api/v1/provider/quotes/{}/approve".format(qid), tk=DT)

    # Status progression
    t("P:Status->ARRIVED", "PATCH", "/api/v1/provider/jobs/{}/status".format(job_id), tk=PT,
      data={"status": "AT_LOCATION"})
    t("P:Status->WORKING", "PATCH", "/api/v1/provider/jobs/{}/status".format(job_id), tk=PT,
      data={"status": "IN_PROGRESS"})
    t("P:Finalize", "POST", "/api/v1/provider/jobs/{}/finalize".format(job_id), tk=PT, data={
        "completion_notes": "Fixed and tested"
    })

    # Driver payment + review
    t("D:PayManual", "POST", "/api/v1/driver/requests/{}/pay/manual".format(job_id), tk=DT,
      data={"payment_method": "cash"})
    t("D:Review", "POST", "/api/v1/driver/requests/{}/reviews".format(job_id), tk=DT,
      data={"rating": 5, "comment": "Excellent service, very fast!"})
    t("D:Rebook", "POST", "/api/v1/driver/requests/{}/rebook".format(job_id), tk=DT)
else:
    print("  No jobs to test lifecycle")

# ========== TECHNICIANS ==========
print("\n=== TECHNICIANS ===")
_, b = t("P:ListTechs", "GET", "/api/v1/provider/technicians/", tk=PT)
techs = gd(b, "data") or gd(b, "results") or []
print("  existing={}".format(len(techs) if isinstance(techs, list) else 0))

_, b = t("P:AddTech", "POST", "/api/v1/provider/technicians/", tk=PT, data={
    "full_name": "Dawit Haile",
    "phone_number": "+251933888777",
    "specialties": ["towing", "tire_change", "battery"]
})
tech_id = gd(b, "data", "id") or gd(b, "id")
tech_pin = gd(b, "data", "pin") or gd(b, "pin")
print("  tech_id={} pin={}".format(tech_id, tech_pin))

# Technician login
TT = ""
if tech_pin:
    _, b = t("T:Login", "POST", "/api/v1/provider/auth/tech/login",
             data={"phone_number": "+251933888777", "pin": str(tech_pin)})
    TT = gd(b, "data", "access") or gd(b, "data", "token") or gd(b, "access") or ""
    print("  tech_token={}...".format(TT[:30]) if TT else "  NO TECH TOKEN")

# ========== INVENTORY ==========
print("\n=== INVENTORY ===")
_, b = t("P:ListInventory", "GET", "/api/v1/provider/inventory/", tk=PT)
print("  parts={}".format(len(gd(b, "data") or gd(b, "results") or [])))

_, b = t("P:AddPart(sparkplug)", "POST", "/api/v1/provider/inventory/", tk=PT, data={
    "name": "Spark Plug (NGK BKR6E)",
    "category_id": 1, "price": 150, "quantity": 50, "min_stock": 10
})
p1 = gd(b, "data", "id") or gd(b, "id")
_, b = t("P:AddPart(oilfilter)", "POST", "/api/v1/provider/inventory/", tk=PT, data={
    "name": "Oil Filter Toyota Genuine",
    "category_id": 2, "price": 450, "quantity": 20, "min_stock": 5
})
p2 = gd(b, "data", "id") or gd(b, "id")

if p1:
    t("P:GetPart", "GET", "/api/v1/provider/inventory/{}".format(p1), tk=PT)
    t("P:PatchPart", "PATCH", "/api/v1/provider/inventory/{}".format(p1), tk=PT,
      data={"price": 175, "quantity": 45})
    t("P:DeductPart", "POST", "/api/v1/provider/inventory/{}/deduct".format(p1), tk=PT,
      data={"quantity": 5, "reason": "Used for tune-up"})

# ========== REVENUE ==========
print("\n=== REVENUE ===")
_, b = t("P:RevenueTxns", "GET", "/api/v1/provider/revenue/transactions", tk=PT)
print("  txns={}".format(len(gd(b, "data") or gd(b, "results") or [])))
t("P:WalkIn", "POST", "/api/v1/provider/revenue/walk-in", tk=PT, data={
    "amount": 2500, "description": "Walk-in brake pad replacement", "customer_name": "Tadesse G."
})
t("P:RevenueExport", "GET", "/api/v1/provider/revenue/export", tk=PT)

# ========== REVIEWS ==========
print("\n=== REVIEWS ===")
_, b = t("P:Reviews", "GET", "/api/v1/provider/reviews/", tk=PT)
print("  reviews={}".format(len(gd(b, "data") or gd(b, "results") or [])))

# ========== ANALYTICS ==========
print("\n=== ANALYTICS ===")
t("P:AnalRevenue", "GET", "/api/v1/provider/analytics/revenue", tk=PT)
t("P:AnalTechs", "GET", "/api/v1/provider/analytics/technicians", tk=PT)
t("P:AnalTopParts", "GET", "/api/v1/provider/analytics/top-parts", tk=PT)

# ========== AVAILABILITY ==========
print("\n=== AVAILABILITY ===")
_, b = t("P:ListSlots", "GET", "/api/v1/provider/availability/", tk=PT)
print("  slots={}".format(len(gd(b, "data") or gd(b, "results") or [])))

_, b = t("P:AddSlot(Mon)", "POST", "/api/v1/provider/availability/", tk=PT, data={
    "day_of_week": 1, "start_time": "08:00", "end_time": "17:00"
})
slot1 = gd(b, "data", "id") or gd(b, "id")
_, b = t("P:AddSlot(Tue)", "POST", "/api/v1/provider/availability/", tk=PT, data={
    "day_of_week": 2, "start_time": "08:00", "end_time": "18:00"
})

if slot1:
    t("P:PatchSlot", "PATCH", "/api/v1/provider/availability/{}/".format(slot1), tk=PT,
      data={"end_time": "19:00"})
    t("P:DeleteSlot", "DELETE", "/api/v1/provider/availability/{}/".format(slot1), tk=PT)

# Unavailable dates
_, b = t("P:ListUnavail", "GET", "/api/v1/provider/availability/unavailable/", tk=PT)
_, b = t("P:AddUnavail", "POST", "/api/v1/provider/availability/unavailable/", tk=PT, data={
    "date": "2026-05-25", "reason": "Holiday - Eid"
})
uavail_id = gd(b, "data", "id") or gd(b, "id")
if uavail_id:
    t("P:DeleteUnavail", "DELETE", "/api/v1/provider/availability/unavailable/{}/".format(uavail_id), tk=PT)

# ========== PROVIDER NOTIFICATIONS ==========
print("\n=== PROVIDER NOTIFS ===")
_, b = t("P:Notifs", "GET", "/api/v1/provider/notifications/", tk=PT)
print("  notifs={}".format(len(gd(b, "data") or [])))

# ================================================================
# SUMMARY
# ================================================================
print("\n" + "=" * 60)
print("PHASE 2 SUMMARY")
print("=" * 60)
total = len(R)
passed = sum(1 for r in R if r[0] == "P")
warns = sum(1 for r in R if r[0] == "W")
fails = sum(1 for r in R if r[0] in ("F", "E"))
print("TOTAL: {} | PASS: {} | WARN: {} | FAIL: {}".format(total, passed, warns, fails))

if fails:
    print("\n--- FAILURES (500/Error) ---")
    for r in R:
        if r[0] in ("F", "E"):
            print("  [{}] {}".format(r[1], r[2]))

if warns:
    print("\n--- WARNINGS ---")
    for r in R:
        if r[0] == "W":
            print("  [{}] {}".format(r[1], r[2]))
