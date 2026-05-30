"""
RoadHero Deep End-to-End QA Test Script
Tests all endpoints with real driver/provider tokens + technician management.
"""
import requests
import json
import sys

BASE = "http://localhost:8000"

DT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc4ODQxOTA0LCJpYXQiOjE3Nzg4NDEwMDQsImp0aSI6IjhkY2RlNjliMjljNTRjODY4MDhhM2RhZWUxNTE2ODhkIiwidXNlcl9pZCI6IjgifQ.50WHwjEjVqU3TjBBLw5IJrz-Z3mqO67Q-Sa38ExmAtY"
PT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc4ODQyMjQxLCJpYXQiOjE3Nzg4NDEzNDEsImp0aSI6ImFmZTI3ZTU0MDM2NjQ2YzBiMzhjYjI3MDU4NDMyYjQ3IiwidXNlcl9pZCI6IjkifQ.CQa2K0aZsTH2RVr3eBuXb582Z4SR06CRKWggIzvHQnk"
DR = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc3OTQ0NTgwNCwiaWF0IjoxNzc4ODQxMDA0LCJqdGkiOiIxY2U5NTYxYWM1MTE0OWUwOWQxOWYyN2I2YTY5OWQyZiIsInVzZXJfaWQiOiI4In0.y7ilM4b3peliXTAvJ1d5u9C16bAlkrrUl98rukPbAxw"

RESULTS = []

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
        RESULTS.append((icon, r.status_code, name))
        print("[{}][{}] {}".format(icon, r.status_code, name))
        if r.status_code >= 400:
            print("  " + json.dumps(b)[:300])
        return r.status_code, b
    except Exception as e:
        RESULTS.append(("E", 0, name))
        print("[E] {}: {}".format(name, e))
        return 0, {}


def gd(b, *keys):
    """Safe nested dict get"""
    for k in keys:
        if isinstance(b, dict):
            b = b.get(k)
        else:
            return None
    return b


print("=" * 60)
print("ROADHERO DEEP E2E TEST")
print("=" * 60)

# ========== 1. DRIVER PROFILE ==========
print("\n=== 1. DRIVER PROFILE ===")
_, b = t("D:Profile GET", "GET", "/api/v1/driver/users/me", tk=DT)
print("  name={}".format(gd(b, "data", "full_name")))
t("D:Profile PATCH", "PATCH", "/api/v1/driver/users/me", tk=DT, data={"full_name": "Abebe Kebede"})
t("D:Settings GET", "GET", "/api/v1/driver/users/me/settings", tk=DT)
t("D:Settings PATCH", "PATCH", "/api/v1/driver/users/me/settings", tk=DT,
  data={"language": "EN", "push_notifications": True})

# ========== 2. META ==========
print("\n=== 2. META / REFERENCE ===")
_, b = t("D:VehicleMakes", "GET", "/api/v1/driver/meta/vehicle-makes", tk=DT)
print("  makes={}".format(len(gd(b, "data") or [])))
_, b = t("D:Models(Toyota)", "GET", "/api/v1/driver/meta/vehicle-makes/1/models", tk=DT)
print("  toyota_models={}".format(len(gd(b, "data") or [])))
_, b = t("D:ServiceTypes", "GET", "/api/v1/driver/meta/service-types", tk=DT)
print("  service_types={}".format(len(gd(b, "data") or [])))

# ========== 3. VEHICLES ==========
print("\n=== 3. VEHICLES ===")
_, b = t("D:ListVehicles", "GET", "/api/v1/driver/vehicles/", tk=DT)
print("  vehicles={}".format(len(gd(b, "data") or [])))
_, b = t("D:AddVehicle", "POST", "/api/v1/driver/vehicles/", tk=DT,
         data={"make_id": 2, "model_id": 10, "year": 2021, "plate_number": "AA-E2E-999"})
vid2 = gd(b, "id") or gd(b, "data", "id")
print("  new_vehicle={}".format(vid2))
if vid2:
    t("D:GetVehicle", "GET", "/api/v1/driver/vehicles/{}".format(vid2), tk=DT)
    t("D:PatchVehicle", "PATCH", "/api/v1/driver/vehicles/{}".format(vid2), tk=DT, data={"year": 2023})
    t("D:DeleteVehicle", "DELETE", "/api/v1/driver/vehicles/{}".format(vid2), tk=DT)

# ========== 4. SERVICE REQUESTS (DRIVER) ==========
print("\n=== 4. SERVICE REQUESTS ===")
_, b = t("D:CreateReq(towing)", "POST", "/api/v1/driver/requests/", tk=DT, data={
    "service_type_id": 1, "description": "Car broke down at Megenagna roundabout",
    "location": {"lat": 9.0227, "lng": 38.7864}, "vehicle_id": 4
})
rid = gd(b, "data", "request_id") or gd(b, "data", "id")
print("  request_id={}".format(rid))

_, b = t("D:CreateReq(tire)", "POST", "/api/v1/driver/requests/", tk=DT, data={
    "service_type_id": 2, "description": "Flat tire on Africa Avenue",
    "location": {"lat": 9.0108, "lng": 38.7617}, "is_emergency": True, "vehicle_id": 4
})
rid2 = gd(b, "data", "request_id") or gd(b, "data", "id")
print("  emergency_id={}".format(rid2))

_, b = t("D:ListActive", "GET", "/api/v1/driver/requests/", tk=DT)
print("  active={}".format(len(gd(b, "data") or [])))
t("D:ListHistory", "GET", "/api/v1/driver/requests/?status_group=history", tk=DT)

if rid:
    t("D:ReqDetail", "GET", "/api/v1/driver/requests/{}".format(rid), tk=DT)
    t("D:ReqTracking", "GET", "/api/v1/driver/requests/{}/tracking".format(rid), tk=DT)

if rid2:
    t("D:CancelReq", "POST", "/api/v1/driver/requests/{}/cancel".format(rid2), tk=DT,
      data={"reason": "Found help nearby"})

# ========== 5. DISCOVERY / PROVIDERS ==========
print("\n=== 5. DISCOVERY ===")
_, b = t("D:Nearby(Bole)", "GET", "/api/v1/driver/providers/nearby?lat=9.02&lng=38.75", tk=DT)
print("  nearby_count={}".format(len(gd(b, "data") or [])))
t("D:ProviderDetail(9)", "GET", "/api/v1/driver/providers/9", tk=DT)
t("D:ProviderParts(9)", "GET", "/api/v1/driver/providers/9/spare-parts", tk=DT)

# ========== 6. FAVORITES ==========
print("\n=== 6. FAVORITES ===")
t("D:ListFavs", "GET", "/api/v1/driver/favorites/", tk=DT)
t("D:AddFav(9)", "POST", "/api/v1/driver/favorites/9", tk=DT)
_, b = t("D:ListFavs(check)", "GET", "/api/v1/driver/favorites/", tk=DT)
print("  favs={}".format(len(gd(b, "data") or [])))
t("D:RemoveFav(9)", "DELETE", "/api/v1/driver/favorites/9", tk=DT)

# ========== 7. NOTIFICATIONS ==========
print("\n=== 7. NOTIFICATIONS ===")
_, b = t("D:Notifs", "GET", "/api/v1/driver/notifications/", tk=DT)
print("  notifs={}".format(len(gd(b, "data") or [])))
t("D:ReadAllNotifs", "PUT", "/api/v1/driver/notifications/read-all", tk=DT)

# ========== 8. SUPPORT ==========
print("\n=== 8. SUPPORT ===")
t("D:SupportThreads", "GET", "/api/v1/driver/support/threads", tk=DT)

# ========== 9. UPLOAD ==========
print("\n=== 9. UPLOAD UTILS ===")
t("D:UploadURL", "POST", "/api/v1/driver/utils/upload-url", tk=DT,
  data={"file_name": "photo.jpg", "content_type": "image/jpeg"})

# ========== 10. TOKEN REFRESH ==========
print("\n=== 10. TOKEN REFRESH ===")
_, b = t("D:TokenRefresh", "POST", "/api/v1/driver/auth/token/refresh/", data={"refresh": DR})
new_dt = gd(b, "access") or gd(b, "data", "access")
if new_dt:
    DT = new_dt
    print("  refreshed_token={}...".format(DT[:30]))
else:
    print("  refresh_failed, using original token")

# ========== 11. FORGOT PASSWORD ==========
print("\n=== 11. PASSWORD RESET ===")
t("D:ForgotPassword", "POST", "/api/v1/driver/auth/forgot-password", data={"phone_number": "+251912345678"})
t("D:Logout", "POST", "/api/v1/driver/auth/logout", tk=DT)


# ================================================================
# PROVIDER SECTION
# ================================================================
print("\n" + "=" * 60)
print("PROVIDER TESTS")
print("=" * 60)

# ========== 12. PROVIDER PROFILE ==========
print("\n=== 12. PROVIDER PROFILE ===")
t("P:Settings GET", "GET", "/api/v1/provider/profile/settings", tk=PT)
t("P:Settings PATCH", "PATCH", "/api/v1/provider/profile/settings", tk=PT,
  data={"email_notifications": True, "push_notifications": True})
t("P:NotifPrefs GET", "GET", "/api/v1/provider/profile/notification-preferences", tk=PT)
t("P:Availability GET", "GET", "/api/v1/provider/profile/availability", tk=PT)
t("P:ChangePwd", "POST", "/api/v1/provider/profile/change-password", tk=PT,
  data={"old_password": "wrongpass", "new_password": "newpass123"})

# ========== 13. ONBOARDING ==========
print("\n=== 13. ONBOARDING ===")
t("P:Onboard Biz", "PUT", "/api/v1/provider/onboarding/business", tk=PT, data={
    "business_name": "Kassa Auto Garage", "business_type": "garage", "tin_number": "TIN12345"
})
t("P:Onboard Loc", "PUT", "/api/v1/provider/onboarding/location", tk=PT, data={
    "address": "Bole Sub-city, Addis Ababa", "lat": 9.02, "lng": 38.75
})
t("P:SubmitVerify", "POST", "/api/v1/provider/onboarding/submit-verification", tk=PT, data={
    "business_license_url": "https://example.com/license.pdf",
    "tin_certificate_url": "https://example.com/tin.pdf",
    "owner_id_url": "https://example.com/id.jpg"
})

# ========== 14. DASHBOARD ==========
print("\n=== 14. DASHBOARD ===")
_, b = t("P:Dashboard", "GET", "/api/v1/provider/dashboard/metrics", tk=PT)
if isinstance(b, dict):
    d = gd(b, "data")
    if d:
        print("  metrics keys: {}".format(list(d.keys()) if isinstance(d, dict) else "N/A"))

# ========== 15. JOBS ==========
print("\n=== 15. JOBS ===")
_, b = t("P:ListJobs", "GET", "/api/v1/provider/jobs/", tk=PT)
print("  jobs={}".format(len(gd(b, "data") or gd(b, "results") or [])))

# If there are pending jobs, accept the first one
jobs = gd(b, "data") or gd(b, "results") or []
job_id = None
if jobs and isinstance(jobs, list):
    job_id = jobs[0].get("id") if isinstance(jobs[0], dict) else None

if job_id:
    t("P:AcceptJob", "POST", "/api/v1/provider/jobs/{}/accept".format(job_id), tk=PT)
    t("P:UpdateStatus", "PATCH", "/api/v1/provider/jobs/{}/status".format(job_id), tk=PT,
      data={"status": "EN_ROUTE"})
    t("P:JobMessages", "GET", "/api/v1/provider/jobs/{}/messages".format(job_id), tk=PT)

    # Create a quote for the job
    _, qb = t("P:CreateQuote", "POST", "/api/v1/provider/jobs/{}/quotes".format(job_id), tk=PT, data={
        "notes": "Standard tow within 5km"
    })
    qid = gd(qb, "data", "id") or gd(qb, "id")
    print("  quote_id={}".format(qid))

    if qid:
        # Add line items
        t("P:AddQuoteItem", "POST", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT, data={
            "description": "Towing fee (5km)", "unit_price": 500, "quantity": 1
        })
        t("P:AddQuoteItem2", "POST", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT, data={
            "description": "Emergency surcharge", "unit_price": 200, "quantity": 1
        })
        t("P:GetQuote", "GET", "/api/v1/provider/quotes/{}".format(qid), tk=PT)
        t("P:ListQuoteItems", "GET", "/api/v1/provider/quotes/{}/items".format(qid), tk=PT)
        t("P:SubmitQuote", "POST", "/api/v1/provider/quotes/{}/submit".format(qid), tk=PT)
else:
    print("  No jobs available to test quote flow")

# ========== 16. TECHNICIANS ==========
print("\n=== 16. TECHNICIANS ===")
_, b = t("P:ListTechs", "GET", "/api/v1/provider/technicians/", tk=PT)
print("  techs={}".format(len(gd(b, "data") or gd(b, "results") or [])))

# Add a technician
_, b = t("P:AddTech", "POST", "/api/v1/provider/technicians/", tk=PT, data={
    "full_name": "Dawit Haile",
    "phone_number": "+251933999888",
    "specialties": ["towing", "tire_change", "battery"]
})
tech_id = gd(b, "data", "id") or gd(b, "id")
tech_pin = gd(b, "data", "pin") or gd(b, "pin")
print("  tech_id={}, pin={}".format(tech_id, tech_pin))

_, b = t("P:ListTechs(updated)", "GET", "/api/v1/provider/technicians/", tk=PT)
print("  techs_now={}".format(len(gd(b, "data") or gd(b, "results") or [])))

# Technician login
TT = ""
if tech_pin:
    _, b = t("T:Login", "POST", "/api/v1/provider/auth/tech/login",
             data={"phone_number": "+251933999888", "pin": str(tech_pin)})
    TT = gd(b, "data", "access") or gd(b, "data", "token") or gd(b, "access") or ""
    print("  tech_token={}...".format(TT[:30]) if TT else "  NO TECH TOKEN")

# ========== 17. INVENTORY ==========
print("\n=== 17. INVENTORY ===")
_, b = t("P:ListInventory", "GET", "/api/v1/provider/inventory/", tk=PT)
print("  parts={}".format(len(gd(b, "data") or gd(b, "results") or [])))

_, b = t("P:AddPart", "POST", "/api/v1/provider/inventory/", tk=PT, data={
    "name": "Spark Plug (NGK)",
    "category_id": 1,
    "price": 150,
    "quantity": 50,
    "min_stock": 10
})
part_id = gd(b, "data", "id") or gd(b, "id")
print("  new_part={}".format(part_id))

if part_id:
    t("P:GetPart", "GET", "/api/v1/provider/inventory/{}".format(part_id), tk=PT)
    t("P:UpdatePart", "PATCH", "/api/v1/provider/inventory/{}".format(part_id), tk=PT,
      data={"price": 175, "quantity": 45})
    t("P:DeductPart", "POST", "/api/v1/provider/inventory/{}/deduct".format(part_id), tk=PT,
      data={"quantity": 5, "reason": "Used for repair"})

# ========== 18. REVENUE ==========
print("\n=== 18. REVENUE ===")
t("P:RevenueTxns", "GET", "/api/v1/provider/revenue/transactions", tk=PT)
t("P:WalkInRevenue", "POST", "/api/v1/provider/revenue/walk-in", tk=PT, data={
    "amount": 1500, "description": "Walk-in oil change", "customer_name": "Tadesse"
})
t("P:RevenueExport", "GET", "/api/v1/provider/revenue/export", tk=PT)

# ========== 19. REVIEWS ==========
print("\n=== 19. REVIEWS ===")
_, b = t("P:ListReviews", "GET", "/api/v1/provider/reviews/", tk=PT)
print("  reviews={}".format(len(gd(b, "data") or gd(b, "results") or [])))

# ========== 20. NOTIFICATIONS ==========
print("\n=== 20. PROVIDER NOTIFICATIONS ===")
_, b = t("P:Notifs", "GET", "/api/v1/provider/notifications/", tk=PT)
print("  notifs={}".format(len(gd(b, "data") or [])))
t("P:ReadAllNotifs", "PUT", "/api/v1/provider/notifications/read-all", tk=PT)

# ========== 21. ANALYTICS ==========
print("\n=== 21. ANALYTICS ===")
t("P:AnalyticsRevenue", "GET", "/api/v1/provider/analytics/revenue", tk=PT)
t("P:AnalyticsTechs", "GET", "/api/v1/provider/analytics/technicians", tk=PT)
t("P:AnalyticsTopParts", "GET", "/api/v1/provider/analytics/top-parts", tk=PT)

# ========== 22. AVAILABILITY ==========
print("\n=== 22. AVAILABILITY ===")
_, b = t("P:ListAvail", "GET", "/api/v1/provider/availability/", tk=PT)
print("  slots={}".format(len(gd(b, "data") or gd(b, "results") or [])))
_, b = t("P:AddAvail", "POST", "/api/v1/provider/availability/", tk=PT, data={
    "day_of_week": 1, "start_time": "08:00", "end_time": "17:00"
})
avail_id = gd(b, "data", "id") or gd(b, "id")
if avail_id:
    t("P:UpdateAvail", "PATCH", "/api/v1/provider/availability/{}/".format(avail_id), tk=PT,
      data={"end_time": "18:00"})

t("P:ListUnavail", "GET", "/api/v1/provider/availability/unavailable/", tk=PT)
t("P:AddUnavail", "POST", "/api/v1/provider/availability/unavailable/", tk=PT, data={
    "date": "2026-05-20", "reason": "Public Holiday"
})

# ========== 23. DRIVER SEES QUOTE / PAYMENT ==========
print("\n=== 23. DRIVER QUOTE APPROVAL ===")
if rid:
    # Driver checks their request for quotes
    _, b = t("D:ReqDetail(post-quote)", "GET", "/api/v1/driver/requests/{}".format(rid), tk=DT)
    # If quote was submitted, driver approves it
    # Payment flow
    t("D:PayChapa", "POST", "/api/v1/driver/requests/{}/pay/chapa".format(rid), tk=DT)
    t("D:PayManual", "POST", "/api/v1/driver/requests/{}/pay/manual".format(rid), tk=DT,
      data={"payment_method": "cash"})

# ========== 24. REVIEWS (driver) ==========
print("\n=== 24. DRIVER REVIEW ===")
if rid:
    t("D:SubmitReview", "POST", "/api/v1/driver/requests/{}/reviews".format(rid), tk=DT,
      data={"rating": 5, "comment": "Great service, very fast!"})

# ========== 25. SECURITY CHECKS ==========
print("\n=== 25. SECURITY ===")
t("NoAuth:Profile", "GET", "/api/v1/driver/users/me")
t("Drv->ProvDash", "GET", "/api/v1/provider/dashboard/metrics", tk=DT)
t("Prov->DrvVehicles", "GET", "/api/v1/driver/vehicles/", tk=PT)
t("InvalidToken", "GET", "/api/v1/driver/users/me", tk="invalid.token.here")

# ========== 26. LEGACY ENDPOINTS ==========
print("\n=== 26. LEGACY / SHARED ===")
t("Legacy:Login", "POST", "/api/v1/auth/login/", data={
    "phone_number": "+251912345678", "password": "test123"
})
t("Legacy:Services", "GET", "/api/v1/services/", tk=DT)
t("Legacy:Inventory", "GET", "/api/v1/inventory/parts/", tk=PT)
t("Legacy:Notifications", "GET", "/api/v1/notifications/", tk=DT)

# ========== 27. API DOCS ==========
print("\n=== 27. DOCS ===")
t("Schema", "GET", "/api/schema/")
t("SwaggerUI", "GET", "/api/docs/")
t("Redoc", "GET", "/api/redoc/")
t("Admin", "GET", "/admin/")

# ================================================================
# SUMMARY
# ================================================================
print("\n" + "=" * 60)
print("FINAL SUMMARY")
print("=" * 60)
total = len(RESULTS)
passed = sum(1 for r in RESULTS if r[0] == "P")
warns = sum(1 for r in RESULTS if r[0] == "W")
fails = sum(1 for r in RESULTS if r[0] in ("F", "E"))
print("TOTAL: {} | PASS: {} | WARN: {} | FAIL: {}".format(total, passed, warns, fails))

if fails:
    print("\n--- FAILURES (500/Error) ---")
    for r in RESULTS:
        if r[0] in ("F", "E"):
            print("  [{}] {}".format(r[1], r[2]))

print("\n--- WARNINGS (4xx expected) ---")
for r in RESULTS:
    if r[0] == "W":
        print("  [{}] {}".format(r[1], r[2]))
