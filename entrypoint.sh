#!/bin/sh
set -e

# Internal constants — must match app/config.py
PROMETHEUS_MULTIPROC_DIR="${TMPDIR:-/tmp}/wikilavalleja_prometheus"

echo "Setting up Prometheus multiprocess directory at $PROMETHEUS_MULTIPROC_DIR"
rm -rf "$PROMETHEUS_MULTIPROC_DIR"
mkdir -p "$PROMETHEUS_MULTIPROC_DIR"
export PROMETHEUS_MULTIPROC_DIR

echo "Running database migrations..."
# python -B: do not write .pyc files
# python -u: unbuffered stdout/stderr for live logs
if ! python -B -u -m flask db upgrade; then
    echo "FATAL: Database migration failed. The application will not start."
    echo "To recover: inspect the migration error, fix the issue, and restart."
    exit 1
fi

echo "Starting Gunicorn..."
exec gunicorn -c /app/gunicorn.conf.py "wsgi:app"
