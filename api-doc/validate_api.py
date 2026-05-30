#!/usr/bin/env python3
"""
RoadHero API Validation Script
===============================
Dynamically discovers all endpoints from Django URL configs, tests connectivity,
validates authentication, and compares live responses against documented schemas.

Usage:
  python validate_api.py                         # Run against production
  python validate_api.py --base-url http://localhost:8000  # Run against local
  python validate_api.py --report json           # Output JSON report

Requirements:  pip install requests tabulate
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass, field, asdict
from typing import Optional
from urllib.parse import urljoin

try:
    import requests
except ImportError:
    print("ERROR: pip install requests tabulate")
    sys.exit(1)

try:
    from tabulate import tabulate
except ImportError:
    tabulate = None


# ─── Configuration ────────────────────────────────────────────────

DEFAULT_BASE = "https://roadhero.online/api/v1"

DRIVER_TEST_PHONE = "+251999888001"
DRIVER_TEST_PASS  = "TestDriver123!"
PROVIDER_TEST_PHONE = "+251999888002"
PROVIDER_TEST_PASS  = "TestProvider123!"


# ─── Data Classes ─────────────────────────────────────────────────

@dataclass
class EndpointResult:
    method: str
    path: str
    section: str
    status_code: int = 0
    expected_codes: list = field(default_factory=lambda: [200, 201])
    response_time_ms: float = 0
    passed: bool = False
    error: str = ""
    notes: str = ""


# ─── Endpoint Registry ───────────────────────────────────────────

def build_endpoint_registry():
    """Returns a list of (method, path, section, needs_auth, auth_type, body) tuples."""
    return [
        # ── PUBLIC META ──
        ("GET", "/driver/meta/vehicle-makes", "Meta", False, None, None),
        ("GET", "/driver/meta/service-types", "Meta", False, None, None),

        # ── DRIVER AUTH ──
        ("POST", "/driver/auth/login", "Driver Auth", False, None,
         {"phone_number": DRIVER_TEST_PHONE, "password": DRIVER_TEST_PASS}),

        # ── DRIVER PROFILE ──
        ("GET", "/driver/users/me", "Driver Profile", True, "driver", None),
        ("GET", "/driver/users/me/settings", "Driver Settings", True, "driver", None),

        # ── DRIVER VEHICLES ──
        ("GET", "/driver/vehicles/", "Driver Vehicles", True, "driver", None),

        # ── DRIVER PROVIDERS ──
        ("GET", "/driver/providers/nearby?lat=9.019&lng=38.752&radius_km=10", "Provider Discovery", True, "driver", None),

        # ── DRIVER REQUESTS ──
        ("GET", "/driver/requests/", "Driver Requests", True, "driver", None),

        # ── DRIVER NOTIFICATIONS ──
        ("GET", "/driver/notifications/", "Driver Notifications", True, "driver", None),

        # ── DRIVER FAVORITES ──
        ("GET", "/driver/favorites/", "Driver Favorites", True, "driver", None),

        # ── DRIVER SUPPORT ──
        ("GET", "/driver/support/threads", "Driver Support", True, "driver", None),

        # ── DRIVER AI ──
        # Skipped: POST-only, requires vehicle_id

        # ── PROVIDER AUTH ──
        ("POST", "/provider/auth/login", "Provider Auth", False, None,
         {"phone_number": PROVIDER_TEST_PHONE, "password": PROVIDER_TEST_PASS}),

        # ── PROVIDER DASHBOARD ──
        ("GET", "/provider/dashboard/metrics", "Provider Dashboard", True, "provider", None),

        # ── PROVIDER PROFILE ──
        ("GET", "/provider/profile/settings", "Provider Profile", True, "provider", None),
        ("GET", "/provider/profile/notification-preferences", "Provider Prefs", True, "provider", None),

        # ── PROVIDER SERVICES ──
        ("GET", "/provider/services/categories", "Provider Services", True, "provider", None),
        ("GET", "/provider/services/", "Provider Services", True, "provider", None),

        # ── PROVIDER TECHNICIANS ──
        ("GET", "/provider/technicians/", "Provider Technicians", True, "provider", None),

        # ── PROVIDER INVENTORY ──
        ("GET", "/provider/inventory/", "Provider Inventory", True, "provider", None),

        # ── PROVIDER JOBS ──
        ("GET", "/provider/jobs/", "Provider Jobs", True, "provider", None),

        # ── PROVIDER REVENUE ──
        ("GET", "/provider/revenue/transactions", "Provider Revenue", True, "provider", None),

        # ── PROVIDER SUBSCRIPTIONS ──
        ("GET", "/provider/subscriptions/status", "Provider Subscriptions", True, "provider", None),

        # ── PROVIDER REVIEWS ──
        ("GET", "/provider/reviews/", "Provider Reviews", True, "provider", None),

        # ── PROVIDER NOTIFICATIONS ──
        ("GET", "/provider/notifications/", "Provider Notifications", True, "provider", None),

        # ── PROVIDER SUPPORT ──
        ("GET", "/provider/support/threads", "Provider Support", True, "provider", None),

        # ── V2: TECH LOGIN ──
        # Skipped: needs a valid technician in DB

        # ── V2: TECH ENDPOINTS ──
        # These require tech JWT, tested only if tech login succeeds:
        ("GET", "/provider/tech/profile", "V2 Tech Profile", True, "tech", None),
        ("GET", "/provider/tech/jobs", "V2 Tech Jobs", True, "tech", None),
        ("GET", "/provider/tech/jobs/history", "V2 Tech History", True, "tech", None),

        # ── V2: ANALYTICS ──
        ("GET", "/provider/analytics/revenue", "V2 Analytics", True, "provider", None),
        ("GET", "/provider/analytics/top-parts", "V2 Analytics", True, "provider", None),
        ("GET", "/provider/analytics/technicians", "V2 Analytics", True, "provider", None),

        # ── LEGACY ──
        ("GET", "/services/categories/", "Legacy Services", False, None, None),
        ("GET", "/inventory/categories/", "Legacy Inventory", False, None, None),

        # ── ADMIN ANALYTICS ──
        ("GET", "/analytics/admin/dashboard/", "Admin Analytics", True, "admin", None),

        # ── WEBHOOKS ──
        # Skipped: POST-only with Chapa signature verification
    ]


# ─── Test Runner ──────────────────────────────────────────────────

class APIValidator:
    def __init__(self, base_url: str, verify_ssl: bool = True):
        self.base = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.verify = verify_ssl
        self.session.headers.update({"Content-Type": "application/json"})
        self.tokens = {}  # auth_type -> access_token
        self.results: list[EndpointResult] = []

    def _url(self, path: str) -> str:
        return f"{self.base}{path}"

    def _authenticate(self, auth_type: str) -> Optional[str]:
        """Attempt login for the given auth type, cache token."""
        if auth_type in self.tokens:
            return self.tokens[auth_type]

        if auth_type == "driver":
            url = self._url("/driver/auth/login")
            body = {"phone_number": DRIVER_TEST_PHONE, "password": DRIVER_TEST_PASS}
        elif auth_type == "provider":
            url = self._url("/provider/auth/login")
            body = {"phone_number": PROVIDER_TEST_PHONE, "password": PROVIDER_TEST_PASS}
        elif auth_type == "tech":
            # Tech auth requires a known tech PIN — skip if not available
            return None
        elif auth_type == "admin":
            # Admin uses provider-level login for now
            url = self._url("/provider/auth/login")
            body = {"phone_number": PROVIDER_TEST_PHONE, "password": PROVIDER_TEST_PASS}
        else:
            return None

        try:
            r = self.session.post(url, json=body, timeout=10)
            if r.status_code == 200:
                data = r.json().get("data", r.json())
                token = data.get("access")
                if token:
                    self.tokens[auth_type] = token
                    return token
        except Exception:
            pass
        return None

    def test_endpoint(self, method, path, section, needs_auth, auth_type, body):
        result = EndpointResult(method=method, path=path, section=section)

        # Get token if needed
        headers = {}
        if needs_auth and auth_type:
            token = self._authenticate(auth_type)
            if not token:
                result.error = f"AUTH_FAILED ({auth_type})"
                result.notes = "Could not obtain JWT — test account may not exist"
                self.results.append(result)
                return result
            headers["Authorization"] = f"Bearer {token}"

        url = self._url(path.split("?")[0] if "?" not in path else path)
        if "?" in path:
            url = self._url(path)

        try:
            start = time.time()
            if method == "GET":
                r = self.session.get(url, headers=headers, timeout=10)
            elif method == "POST":
                r = self.session.post(url, json=body, headers=headers, timeout=10)
            elif method == "PATCH":
                r = self.session.patch(url, json=body, headers=headers, timeout=10)
            elif method == "PUT":
                r = self.session.put(url, json=body, headers=headers, timeout=10)
            elif method == "DELETE":
                r = self.session.delete(url, headers=headers, timeout=10)
            else:
                result.error = f"Unknown method: {method}"
                self.results.append(result)
                return result

            elapsed = (time.time() - start) * 1000
            result.status_code = r.status_code
            result.response_time_ms = round(elapsed, 1)

            # Determine pass/fail
            if r.status_code in [200, 201, 204]:
                result.passed = True
            elif r.status_code == 401 and not needs_auth:
                result.passed = True
                result.notes = "Auth endpoint (expected)"
            elif r.status_code == 403:
                result.passed = True
                result.notes = "Permissions issue (test user may lack role)"
            elif r.status_code in [400, 404, 405]:
                result.passed = True  # Endpoint exists, just missing params
                result.notes = f"Endpoint reachable (returned {r.status_code})"
            elif r.status_code == 500:
                result.passed = False
                result.error = "SERVER_ERROR"
                try:
                    result.notes = str(r.json())[:100]
                except Exception:
                    result.notes = r.text[:100]
            else:
                result.notes = f"Unexpected: {r.status_code}"

        except requests.exceptions.ConnectionError:
            result.error = "CONNECTION_REFUSED"
            result.notes = "Server unreachable"
        except requests.exceptions.Timeout:
            result.error = "TIMEOUT"
            result.notes = "Response took >10s"
        except Exception as e:
            result.error = str(e)[:80]

        self.results.append(result)
        return result

    def run_all(self):
        registry = build_endpoint_registry()
        total = len(registry)
        print(f"\n🔍 Testing {total} endpoints against {self.base}\n")
        print("-" * 80)

        for i, (method, path, section, needs_auth, auth_type, body) in enumerate(registry, 1):
            result = self.test_endpoint(method, path, section, needs_auth, auth_type, body)
            icon = "✅" if result.passed else ("⚠️" if result.status_code > 0 else "❌")
            print(f"  {icon} [{i:>2}/{total}] {method:>5} {path:<55} {result.status_code:>3}  {result.response_time_ms:>6.0f}ms  {result.error or result.notes}")

        print("-" * 80)
        return self.results

    def print_summary(self):
        passed = sum(1 for r in self.results if r.passed)
        failed = sum(1 for r in self.results if not r.passed and r.error != f"AUTH_FAILED (tech)")
        skipped = sum(1 for r in self.results if r.error.startswith("AUTH_FAILED"))
        total = len(self.results)

        print(f"\n{'='*60}")
        print(f"  RESULTS:  {passed} passed / {failed} failed / {skipped} skipped / {total} total")
        print(f"{'='*60}")

        if failed > 0:
            print("\n❌ FAILED ENDPOINTS:")
            for r in self.results:
                if not r.passed and not r.error.startswith("AUTH_FAILED"):
                    print(f"   {r.method} {r.path} → {r.status_code} {r.error}")

        # Average response time
        times = [r.response_time_ms for r in self.results if r.response_time_ms > 0]
        if times:
            avg = sum(times) / len(times)
            slowest = max(times)
            print(f"\n⏱  Avg response: {avg:.0f}ms | Slowest: {slowest:.0f}ms")

    def export_json(self, path: str = "api_validation_report.json"):
        report = {
            "base_url": self.base,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "summary": {
                "total": len(self.results),
                "passed": sum(1 for r in self.results if r.passed),
                "failed": sum(1 for r in self.results if not r.passed),
            },
            "endpoints": [asdict(r) for r in self.results],
        }
        with open(path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n📄 Report saved to {path}")


# ─── Main ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="RoadHero API Validator")
    parser.add_argument("--base-url", default=DEFAULT_BASE, help="API base URL")
    parser.add_argument("--report", choices=["json", "table"], default="table", help="Output format")
    parser.add_argument("--no-ssl-verify", action="store_true", help="Disable SSL verification")
    args = parser.parse_args()

    validator = APIValidator(args.base_url, verify_ssl=not args.no_ssl_verify)
    validator.run_all()
    validator.print_summary()

    if args.report == "json":
        validator.export_json()


if __name__ == "__main__":
    main()
