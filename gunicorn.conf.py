"""Gunicorn configuration for Wiki Lavalleja.

No environment variables are consumed; all tunings are internal constants
aligned with the simplification policy.
"""
from prometheus_client import multiprocess


bind = "0.0.0.0:5000"

workers = 4
worker_class = "gthread"
threads = 4

timeout = 60
graceful_timeout = 30
keepalive = 5

# Recycle workers to contain leaks
max_requests = 1000
max_requests_jitter = 100

worker_tmp_dir = "/dev/shm"

capture_output = True
accesslog = "-"
errorlog = "-"
loglevel = "info"

preload_app = False


def child_exit(server, worker):
    multiprocess.mark_process_dead(worker.pid)
