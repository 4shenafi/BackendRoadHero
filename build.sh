#!/usr/bin/env bash
# Render.com build script
set -e

echo "=== Installing Python dependencies ==="
pip install -r requirements/prod.txt

echo "=== Enabling PostGIS extension ==="
python manage.py shell -c "
from django.db import connection
with connection.cursor() as cursor:
    cursor.execute('CREATE EXTENSION IF NOT EXISTS postgis;')
    print('PostGIS extension ready.')
"

echo "=== Running database migrations ==="
python manage.py migrate --noinput

echo "=== Collecting static files ==="
python manage.py collectstatic --noinput

echo "=== Build complete ==="
