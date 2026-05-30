import os
import re
from pathlib import Path
from fnmatch import fnmatch

OUTPUT_FILE = "backend_ai_context.txt"

# =========================================================
# ROADHERO BACKEND AI CONTEXT COMPILER
# =========================================================

MAX_FILE_SIZE_KB = 250
MAX_LINES_PER_FILE = 2500

# =========================================================
# EXCLUDED DIRECTORIES
# =========================================================

EXCLUDE_DIRS = {
    ".git",
    ".github",
    ".idea",
    ".vscode",

    "__pycache__",
    "migrations",

    "env",
    "venv",
    ".venv",

    "node_modules",

    "static",
    "staticfiles",
    "media",

    ".pytest_cache",
    ".mypy_cache",

    "vendor",
    "webfonts",
    "fonts",

    "coverage",
}

# =========================================================
# EXCLUDED FILES
# =========================================================

EXCLUDE_FILES = {
    OUTPUT_FILE,

    ".DS_Store",

    "db.sqlite3",

    ".env",
    ".env.dev",
    ".env.prod",

    "roadhero-key.pem",

    # old combiners
    "combine.py",
    "combine_backend.py",
}

# =========================================================
# SKIP PATH CONTAINS
# =========================================================

SKIP_PATH_CONTAINS = {

    # frontend/static junk
    "/css/",
    "/js/",
    "/img/",
    "/fonts/",
    "/webfonts/",
    "/vendor/",

    # generated docs
    ".min.",
    ".map",

    # binaries
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",

    # admin templates
    "/templates/admin/",

    # compiled
    "__pycache__",
}

# =========================================================
# IMPORTANT FILES
# =========================================================

IMPORTANT_FILENAMES = {

    # Core
    "manage.py",

    # Docker
    "Dockerfile",
    "Dockerfile.prod",
    "docker-compose.yml",
    "docker-compose.prod.yml",

    # nginx
    "nginx.conf",

    # requirements
    "base.txt",
    "dev.txt",
    "prod.txt",

    # docs
    "README.md",
    "PROJECT_OVERVIEW.md",
    "COMPLETE_API_REFERENCE.md",
    "QUOTE_WORKFLOW_GUIDE.md",
}

# =========================================================
# IMPORTANT PATTERNS
# =========================================================

IMPORTANT_PATTERNS = [

    # apps
    "apps/**/*.py",

    # config
    "config/**/*.py",

    # services
    "services/**/*.py",

    # tasks
    "tasks/**/*.py",

    # docs
    "docs/**/*.md",
    "api-doc/**/*.md",

    # postman
    "postman/*.json",
    "postman/*.md",

    # requirements
    "requirements/*.txt",

    # nginx
    "nginx/*.conf",

    # root scripts
    "*.py",

    # docker
    "*.yml",
    "*.yaml",
]

# =========================================================
# ALLOWED EXTENSIONS
# =========================================================

ALLOWED_EXTENSIONS = {
    ".py",
    ".md",
    ".txt",
    ".json",
    ".yml",
    ".yaml",
    ".conf",
}

# =========================================================
# FILE TYPE DETECTION
# =========================================================

FILE_TYPE_RULES = {

    "urls.py": "URL_ROUTER",
    "_urls.py": "URL_ROUTER",

    "views.py": "API_VIEW",
    "serializers.py": "SERIALIZER",

    "models.py": "MODEL",

    "permissions.py": "PERMISSIONS",

    "middleware.py": "MIDDLEWARE",

    "tasks.py": "CELERY_TASK",
    "_tasks.py": "CELERY_TASK",

    "consumers.py": "WEBSOCKET_CONSUMER",
    "routing.py": "WEBSOCKET_ROUTING",

    "services.py": "SERVICE_LAYER",
    "_service.py": "SERVICE_LAYER",

    "validators.py": "VALIDATOR",

    "exceptions.py": "EXCEPTION_HANDLER",

    "response.py": "API_RESPONSE",

    "pagination.py": "PAGINATION",

    "settings": "SETTINGS",

    "Dockerfile": "DOCKER",

    "nginx": "NGINX",

    "postman": "POSTMAN",

    "guide": "DOCUMENTATION",
}

# =========================================================
# REGEX EXTRACTION
# =========================================================

URL_PATTERNS = [
    r'path\([\'"](.+?)[\'"]',
    r're_path\([\'"](.+?)[\'"]',
    r'router\.register\([\'"](.+?)[\'"]',
]

CLASS_PATTERNS = [
    r'class\s+(\w+)\(',
]

MODEL_PATTERNS = [
    r'class\s+(\w+)\(models\.Model\)',
]

TASK_PATTERNS = [
    r'@shared_task',
    r'@app\.task',
]

# =========================================================
# HELPERS
# =========================================================

def should_skip_dir(name: str) -> bool:
    return name in EXCLUDE_DIRS


def is_small_enough(path: Path) -> bool:

    try:
        size_kb = path.stat().st_size / 1024
        return size_kb <= MAX_FILE_SIZE_KB

    except Exception:
        return False


def matches_patterns(relative: str) -> bool:

    for pattern in IMPORTANT_PATTERNS:
        if fnmatch(relative, pattern):
            return True

    return False


def is_important_file(path: Path) -> bool:

    try:
        relative = str(
            path.relative_to(Path.cwd())
        ).replace("\\", "/")

    except Exception:
        return False

    if path.name in EXCLUDE_FILES:
        return False

    for skip in SKIP_PATH_CONTAINS:
        if skip in relative:
            return False

    if path.name in IMPORTANT_FILENAMES:
        return True

    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False

    return matches_patterns(relative)


def detect_file_type(relative: str) -> str:

    for key, value in FILE_TYPE_RULES.items():
        if key in relative:
            return value

    return "FILE"


def extract_matches(patterns, content):

    results = []

    for pattern in patterns:
        matches = re.findall(pattern, content)

        if matches:
            results.extend(matches)

    return sorted(set(results))


def collect_files(root: Path):

    collected = []

    for current_root, dirs, files in os.walk(root):

        dirs[:] = [
            d for d in dirs
            if not should_skip_dir(d)
        ]

        for file in files:

            path = Path(current_root) / file

            try:
                if (
                    is_important_file(path)
                    and is_small_enough(path)
                ):
                    collected.append(path)

            except Exception:
                pass

    return sorted(collected)

# =========================================================
# PRIORITY SORTING
# =========================================================

def priority_score(path: Path) -> int:

    relative = str(path).lower()

    score = 0

    important_keywords = [
        "urls",
        "views",
        "models",
        "services",
        "tasks",
        "consumers",
        "routing",
        "settings",
        "serializers",
    ]

    for keyword in important_keywords:
        if keyword in relative:
            score += 10

    if "apps/" in relative:
        score += 20

    if "config/" in relative:
        score += 15

    return score

# =========================================================
# COMBINE
# =========================================================

def combine(files, output_path: Path):

    files = sorted(
        files,
        key=priority_score,
        reverse=True
    )

    with output_path.open(
        "w",
        encoding="utf-8",
        errors="ignore"
    ) as out:

        out.write(
            "# ======================================================\n"
        )

        out.write(
            "# ROADHERO BACKEND AI CONTEXT\n"
        )

        out.write(
            "# ======================================================\n\n"
        )

        out.write(
            f"# TOTAL FILES: {len(files)}\n\n"
        )

        # ==================================================
        # ROUTE SUMMARY
        # ==================================================

        out.write(
            "# ======================================================\n"
        )

        out.write(
            "# ROUTE SUMMARY\n"
        )

        out.write(
            "# ======================================================\n\n"
        )

        for file_path in files:

            try:

                relative = str(
                    file_path.relative_to(Path.cwd())
                ).replace("\\", "/")

                if "url" not in relative:
                    continue

                content = file_path.read_text(
                    encoding="utf-8",
                    errors="ignore"
                )

                endpoints = extract_matches(
                    URL_PATTERNS,
                    content
                )

                if endpoints:

                    out.write(f"\n# {relative}\n")

                    for ep in endpoints:
                        out.write(f"- {ep}\n")

            except Exception:
                pass

        # ==================================================
        # FILES
        # ==================================================

        for file_path in files:

            try:

                relative = str(
                    file_path.relative_to(Path.cwd())
                ).replace("\\", "/")

                file_type = detect_file_type(relative)

                size_kb = round(
                    file_path.stat().st_size / 1024,
                    2
                )

                content = file_path.read_text(
                    encoding="utf-8",
                    errors="ignore"
                )

                classes = extract_matches(
                    CLASS_PATTERNS,
                    content
                )

                models = extract_matches(
                    MODEL_PATTERNS,
                    content
                )

                endpoints = extract_matches(
                    URL_PATTERNS,
                    content
                )

                lines = content.splitlines()

                if len(lines) > MAX_LINES_PER_FILE:

                    content = "\n".join(
                        lines[:MAX_LINES_PER_FILE]
                    )

                    content += (
                        "\n\n"
                        "# FILE TRUNCATED\n"
                    )

                out.write("\n\n")

                out.write(
                    "# ======================================================\n"
                )

                out.write(
                    f"# FILE: {relative}\n"
                )

                out.write(
                    f"# TYPE: {file_type}\n"
                )

                out.write(
                    f"# SIZE: {size_kb} KB\n"
                )

                out.write(
                    "# ======================================================\n\n"
                )

                if classes:

                    out.write("# CLASSES:\n")

                    for cls in classes:
                        out.write(f"# - {cls}\n")

                    out.write("\n")

                if models:

                    out.write("# MODELS:\n")

                    for model in models:
                        out.write(f"# - {model}\n")

                    out.write("\n")

                if endpoints:

                    out.write("# ENDPOINTS:\n")

                    for ep in endpoints:
                        out.write(f"# - {ep}\n")

                    out.write("\n")

                out.write(content)

            except Exception as e:

                out.write(
                    f"# ERROR READING FILE: {e}\n"
                )

# =========================================================
# MAIN
# =========================================================

def main():

    root = Path.cwd()

    print("\n🔍 Scanning RoadHero backend...\n")

    files = collect_files(root)

    print(f"✅ Included {len(files)} files\n")

    output_path = root / OUTPUT_FILE

    combine(files, output_path)

    print(f"📦 Created: {OUTPUT_FILE}\n")

# =========================================================

if __name__ == "__main__":
    main()
