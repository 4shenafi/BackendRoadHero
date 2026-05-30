#!/usr/bin/env python3
"""Generate all HTML pages for RoadHero API documentation."""
import os, json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENDPOINTS_DIR = os.path.join(BASE_DIR, "endpoints")
os.makedirs(ENDPOINTS_DIR, exist_ok=True)

# Lucide icon helper — renders an inline SVG icon via the Lucide CDN sprite
def icon(name, size=16):
    return f'<i data-lucide="{name}" style="width:{size}px;height:{size}px;"></i>'

def sidebar_html(active=""):
    """Generate sidebar HTML with active state."""
    sections = [
        ("GETTING STARTED", [
            ("index.html", "book-open", "Overview"),
            ("authentication.html", "shield-check", "Authentication"),
            ("concepts.html", "lightbulb", "Core Concepts"),
        ]),
        ("DRIVER API", [
            ("endpoints/driver-meta.html", "database", "Meta & Reference"),
            ("endpoints/driver-auth.html", "key-round", "Auth"),
            ("endpoints/driver-profile.html", "user", "Profile & Settings"),
            ("endpoints/driver-vehicles.html", "car", "Vehicles"),
            ("endpoints/driver-providers.html", "search", "Provider Discovery"),
            ("endpoints/driver-requests.html", "clipboard-list", "Service Requests"),
            ("endpoints/driver-misc.html", "puzzle", "AI, Favorites, Notif."),
            ("endpoints/driver-support.html", "message-square", "Support & Disputes"),
        ]),
        ("PROVIDER API", [
            ("endpoints/provider-auth.html", "lock-keyhole", "Auth & Onboarding"),
            ("endpoints/provider-dashboard.html", "layout-dashboard", "Dashboard & Profile"),
            ("endpoints/provider-services.html", "wrench", "Services & Techs"),
            ("endpoints/provider-inventory.html", "package", "Inventory"),
            ("endpoints/provider-jobs.html", "zap", "Job Queue"),
            ("endpoints/provider-revenue.html", "banknote", "Revenue & Subs"),
            ("endpoints/provider-misc.html", "message-circle", "Messaging & More"),
            ("endpoints/provider-support.html", "message-square", "Support & Disputes"),
        ]),
        ("ENHANCEMENTS", [
            ("endpoints/tech-auth.html", "key-round", "Technician Auth"),
            ("endpoints/quote-engine.html", "receipt", "Quote Engine"),
            ("endpoints/tech-app.html", "hard-hat", "Technician App"),
            ("endpoints/analytics.html", "bar-chart-3", "Analytics"),
        ]),
        ("RESOURCES", [
            ("workflows.html", "git-branch", "Workflows"),
            ("errors.html", "alert-triangle", "Error Handling"),
            ("postman.html", "send", "Postman Collection"),
        ]),
    ]
    h = '<nav class="sidebar">\n'
    for title, links in sections:
        h += f'<div class="sidebar-section"><span class="sidebar-section-title">{title}</span>\n'
        for href, ico, label in links:
            cls = ' active' if href == active else ''
            h += f'<a href="{{{{root}}}}{href}" class="sidebar-link{cls}"><i data-lucide="{ico}"></i> {label}</a>\n'
        h += '</div>\n'
    h += '</nav>\n'
    return h

def page(title, active, content, root=""):
    """Wrap content in full HTML page."""
    sb = sidebar_html(active).replace("{{root}}", root)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} — RoadHero API</title>
<link rel="stylesheet" href="{root}assets/css/styles.css">
</head>
<body>
<header class="header">
  <div class="header-logo">
    <div class="logo-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" width="16" height="16"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg></div>
    <span>RoadHero <span style="color:var(--text-muted);font-weight:400;">API Docs</span></span>
  </div>
  <div class="header-search">
    <i data-lucide="search" class="search-icon-el"></i>
    <input type="text" id="search-input" placeholder="Search endpoints, concepts…">
    <kbd class="search-kbd">/</kbd>
    <div id="search-results" class="search-results"></div>
  </div>
  <nav class="header-nav">
    <a href="{root}index.html"><i data-lucide="book-open" style="width:14px;height:14px;"></i> Docs</a>
    <a href="/api/docs/"><i data-lucide="code-2" style="width:14px;height:14px;"></i> Swagger</a>
  </nav>
</header>
<div class="layout">
{sb}
<main class="main"><div class="content">
{content}
</div></main>
</div>
<script src="https://unpkg.com/lucide@latest/dist/umd/lucide.js"></script>
<script>lucide.createIcons();</script>
<script src="{root}assets/js/app.js"></script>
</body></html>'''

def endpoint_block(eid, method, url, desc, permissions, headers_t, params_t, body_json, body_fields, resp_success, resp_error):
    """Generate a single endpoint documentation block."""
    mc = method.lower()
    perm_html = ""
    perm_map = {
        "Public": ("globe", "perm-public"),
        "Authenticated": ("shield", "perm-auth"),
        "Driver": ("car", "perm-driver"),
        "Provider": ("wrench", "perm-provider"),
        "Technician": ("hard-hat", "perm-auth"),
    }
    for p in permissions:
        ico_name, cls = perm_map.get(p, ("shield", "perm-auth"))
        perm_html += f'<span class="perm-badge {cls}"><i data-lucide="{ico_name}" style="width:12px;height:12px;"></i> {p}</span>'
    if not perm_html:
        perm_html = '<span class="perm-badge perm-public"><i data-lucide="globe" style="width:12px;height:12px;"></i> Public</span>'

    url_formatted = url.replace('{', '<span class="param">{').replace('}', '}</span>')

    h = f'''<div class="endpoint-block" id="{eid}">
<div class="endpoint-header">
  <span class="method-badge method-{mc}">{method}</span>
  <span class="endpoint-url">{url_formatted}</span>
  <span class="toggle-arrow"><i data-lucide="chevron-down" style="width:16px;height:16px;"></i></span>
</div>
<div class="endpoint-body">
<p>{desc}</p>
<p><strong>Permissions:</strong> {perm_html}</p>
'''
    if headers_t:
        h += '<h4><i data-lucide="heading" style="width:14px;height:14px;"></i> Headers</h4><table><thead><tr><th>Header</th><th>Value</th><th>Required</th></tr></thead><tbody>\n'
        for name, val, req in headers_t:
            r = '<span class="required">Required</span>' if req else '<span class="optional">Optional</span>'
            h += f'<tr><td><code>{name}</code></td><td>{val}</td><td>{r}</td></tr>\n'
        h += '</tbody></table>\n'

    if params_t:
        h += '<h4><i data-lucide="filter" style="width:14px;height:14px;"></i> Query Parameters</h4><table><thead><tr><th>Param</th><th>Type</th><th>Description</th><th>Required</th></tr></thead><tbody>\n'
        for name, typ, ddesc, req in params_t:
            r = '<span class="required">Required</span>' if req else '<span class="optional">Optional</span>'
            h += f'<tr><td><code>{name}</code></td><td>{typ}</td><td>{ddesc}</td><td>{r}</td></tr>\n'
        h += '</tbody></table>\n'

    if body_json:
        h += '<h4><i data-lucide="braces" style="width:14px;height:14px;"></i> Request Body</h4>\n'
        ct = "application/json"
        for hn, hv, hr in headers_t:
            if hn.lower() == "content-type":
                ct = hv
                break
        h += code_tabs(method + ' ' + url, body_json, ct)
        if body_fields:
            h += '<table><thead><tr><th>Field</th><th>Type</th><th>Description</th><th>Required</th></tr></thead><tbody>\n'
            for name, typ, ddesc, req in body_fields:
                r = '<span class="required">Required</span>' if req else '<span class="optional">Optional</span>'
                h += f'<tr><td><code>{name}</code></td><td>{typ}</td><td>{ddesc}</td><td>{r}</td></tr>\n'
            h += '</tbody></table>\n'

    if resp_success:
        h += '<h4><i data-lucide="check-circle-2" style="width:14px;height:14px;color:var(--accent-green);"></i> Success Response</h4>\n'
        h += f'<div class="response-block"><span class="response-status status-2xx">200 OK</span>\n'
        h += f'<div class="code-block"><pre>{resp_success}</pre></div></div>\n'
    if resp_error:
        h += '<h4><i data-lucide="x-circle" style="width:14px;height:14px;color:var(--accent-red);"></i> Error Response</h4>\n'
        h += f'<div class="response-block"><span class="response-status status-4xx">4xx Error</span>\n'
        h += f'<div class="code-block"><pre>{resp_error}</pre></div></div>\n'

    h += '</div></div>\n'
    return h

def code_tabs(label, body_json, content_type="application/json"):
    """Generate code tabs for curl, JS, Python."""
    is_multi = "multipart" in content_type.lower()

    # Extract method and URL path from label like "POST /api/v1/driver/..."
    parts = label.split(" ", 1)
    method = parts[0] if len(parts) > 1 else "POST"
    url_path = parts[1].lstrip("/") if len(parts) > 1 else ""
    method_upper = method.upper()
    method_lower = method.lower()

    if is_multi:
        curl_flags = ""
        for k, v in body_json.items():
            if "(file" in str(v).lower() or "(binary" in str(v).lower():
                curl_flags += f' \\\n  -F "{k}=@/path/to/file"'
            elif isinstance(v, (dict, list)):
                curl_flags += f' \\\n  -F "{k}={json.dumps(v)}"'
            else:
                curl_flags += f' \\\n  -F "{k}={v}"'

        js_body = "  const formData = new FormData();\n"
        for k, v in body_json.items():
            if "(file" in str(v).lower() or "(binary" in str(v).lower():
                js_body += f'  formData.append("{k}", fileInput.files[0]);\n'
            elif isinstance(v, (dict, list)):
                js_body += f'  formData.append("{k}", JSON.stringify({json.dumps(v)}));\n'
            else:
                js_body += f'  formData.append("{k}", "{v}");\n'
        js_body += "  body: formData"

        py_files = []
        py_data = []
        for k, v in body_json.items():
            if "(file" in str(v).lower() or "(binary" in str(v).lower():
                py_files.append(f'  "{k}": open("file.jpg", "rb")')
            else:
                py_data.append(f'  "{k}": {json.dumps(v)}')
        py_body = "files = {\n" + ",\n".join(py_files) + "\n}" if py_files else ""
        if py_data:
            py_body += "\ndata = {\n" + ",\n".join(py_data) + "\n}"
        py_req_args = "headers=headers"
        if py_files:
            py_req_args += ", files=files"
        if py_data:
            py_req_args += ", data=data"
        py_req = f"requests.{method_lower}(url, {py_req_args})"
    else:
        body_str = json.dumps(body_json, indent=2)
        curl_flags = f" \\\n  -d '{body_str}'" if body_json else ""
        js_body = f"  body: JSON.stringify({body_str})"
        py_body = f"body = {body_str}"
        py_req = f"requests.{method_lower}(url, headers=headers, json=body)"

    # Build curl header flags
    curl_headers = f' \\\n  -H "Authorization: Bearer {{{{access_token}}}}"'
    if not is_multi:
        curl_headers += f' \\\n  -H "Content-Type: application/json"'

    # Build JS headers
    js_headers = '    "Authorization": `Bearer ${accessToken}`'
    if not is_multi:
        js_headers += ',\n    "Content-Type": "application/json"'

    return f'''<div class="code-tabs">
<div class="code-tab-nav">
  <button class="code-tab-btn active" data-tab="curl"><i data-lucide="terminal" style="width:13px;height:13px;"></i> cURL</button>
  <button class="code-tab-btn" data-tab="js"><i data-lucide="file-json" style="width:13px;height:13px;"></i> JavaScript</button>
  <button class="code-tab-btn" data-tab="py"><i data-lucide="file-code-2" style="width:13px;height:13px;"></i> Python</button>
</div>
<div class="code-tab-content active" data-pane="curl">
<div class="code-block"><div class="code-header"><span class="label">Request</span><button class="code-copy"><i data-lucide="copy" style="width:12px;height:12px;"></i> Copy</button></div>
<pre>curl -X {method_upper} {{{{base_url}}}}/{url_path}{curl_headers}{curl_flags}</pre>
</div></div>
<div class="code-tab-content" data-pane="js">
<div class="code-block"><div class="code-header"><span class="label">JavaScript (fetch)</span><button class="code-copy"><i data-lucide="copy" style="width:12px;height:12px;"></i> Copy</button></div>
<pre>const res = await fetch(`${{BASE_URL}}/{url_path}`, {{
  method: "{method_upper}",
  headers: {{
{js_headers}
  }},
{js_body}
}});
const data = await res.json();</pre>
</div></div>
<div class="code-tab-content" data-pane="py">
<div class="code-block"><div class="code-header"><span class="label">Python (requests)</span><button class="code-copy"><i data-lucide="copy" style="width:12px;height:12px;"></i> Copy</button></div>
<pre>import requests

url = f"{{base_url}}/{url_path}"
headers = {{"Authorization": f"Bearer {{access_token}}"}}
{py_body}

resp = {py_req}
data = resp.json()</pre>
</div></div>
</div>
'''

def write_page(filename, html, subdir=False):
    path = os.path.join(ENDPOINTS_DIR if subdir else BASE_DIR, filename)
    with open(path, 'w') as f:
        f.write(html)
    print(f"  ✅ {filename}")

if __name__ == "__main__":
    print("Run generate_docs_build.py instead")
