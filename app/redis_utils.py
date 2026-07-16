"""Redis connection helpers.

Only consumes the canonical ``REDIS_URL`` environment variable through
``current_app.config``. The legacy ``REDIS_HOST`` / ``REDIS_PORT`` /
``REDIS_DB`` / ``REDIS_PASSWORD`` fallback has been removed; the connection
URL is the single source of truth.
"""
from __future__ import annotations

import logging

import redis

from app.config import REDIS_PROBE_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)


def init_redis(app) -> bool:
    """Probe Redis using the canonical ``REDIS_URL``.

    On success sets ``app.config['REDIS_AVAILABLE'] = True``; otherwise logs a
    warning and continues with the in-memory limiter fallback. Never raises.
    """
    redis_url = (app.config.get("REDIS_URL") or "").strip()

    if not redis_url:
        app.logger.warning("REDIS_URL no configurada. Redis no estará disponible.")
        app.config["REDIS_AVAILABLE"] = False
        return False

    try:
        client = redis.from_url(
            redis_url,
            socket_connect_timeout=REDIS_PROBE_TIMEOUT_SECONDS,
            socket_timeout=REDIS_PROBE_TIMEOUT_SECONDS,
        )
        client.ping()
        app.config["REDIS_AVAILABLE"] = True
        app.logger.info(f"Redis disponible en: {redis_url}")
        return True
    except Exception as exc:
        app.config["REDIS_AVAILABLE"] = False
        app.logger.warning(
            f"Redis no disponible ({redis_url}): {exc}. "
            "Rate limiting usando memoria local."
        )
        return False
