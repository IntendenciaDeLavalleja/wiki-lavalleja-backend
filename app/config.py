"""Centralized configuration for Wiki Lavalleja backend.

Aligned with the sample-backend philosophy: one canonical environment variable
per setting, no aliases, no derivable values exposed, technical tunings as
internal constants.

The only environment variables consumed are the 23 listed in
``ENVIRONMENT_SIMPLIFICATION_ANALYSIS.md``. Everything else is a constant
or is derived at runtime.
"""
from __future__ import annotations

import os
from datetime import timedelta
from typing import Iterable

from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------------------------
# Boolean / list parsers
# ---------------------------------------------------------------------------

_TRUE_TOKENS = {"true", "1", "t", "yes", "y", "on"}
_FALSE_TOKENS = {"false", "0", "f", "no", "n", "off", ""}


def parse_bool(value: str | None, default: bool = False) -> bool:
    """Robust boolean parser.

    Accepts ``true/false``, ``1/0``, ``yes/no``, ``on/off`` (case-insensitive).
    Empty strings fall back to the provided default. Rejects everything else
    by returning the default (no implicit truthiness).
    """
    if value is None:
        return default
    normalized = str(value).strip().lower()
    if normalized in _TRUE_TOKENS:
        return True
    if normalized in _FALSE_TOKENS:
        return False
    return default


def parse_int(value: str | None, default: int) -> int:
    """Parse an integer env value, falling back to ``default`` on error."""
    if value is None or str(value).strip() == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def parse_cors_origins(value: str | None) -> list[str]:
    """Parse a comma-separated CORS origins string into a clean list.

    Strips whitespace, drops empty entries, removes duplicates, preserves order.
    """
    if not value:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for raw in value.split(","):
        item = raw.strip()
        if not item or item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def parse_redis_url(value: str | None) -> str:
    """Return the canonical Redis URL from the canonical env var."""
    return (value or "").strip()


# ---------------------------------------------------------------------------
# Internal constants (no environment exposure)
# ---------------------------------------------------------------------------

# Database
DB_POOL_RECYCLE = 1800
DB_POOL_TIMEOUT = 30
DB_POOL_SIZE = 10
DB_MAX_OVERFLOW = 20

# Security
PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
SESSION_COOKIE_HTTPONLY = True
REMEMBER_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB upload cap

# 2FA
TWO_FA_CODE_TTL_MINUTES = 10
TWO_FA_CODE_LENGTH = 6
MAX_2FA_ATTEMPTS = 5
RATELIMIT_LOGIN = "5 per minute"
RATELIMIT_2FA = "10 per minute"

# Media processing
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MEDIA_MAX_WIDTH = 12000
MEDIA_MAX_HEIGHT = 12000
MEDIA_WEBP_QUALITY = 85
MEDIA_SMALL_WIDTH = 480
MEDIA_MEDIUM_WIDTH = 960
MEDIA_LARGE_WIDTH = 1600

# Redis probe
REDIS_PROBE_TIMEOUT_SECONDS = 2

# MinIO
MINIO_PRESIGNED_EXPIRY_SECONDS = 3600
MINIO_BUCKET_DEFAULT = "wikilavalleja-media"

# Prometheus
import tempfile
PROMETHEUS_MULTIPROC_DIR = os.path.join(tempfile.gettempdir(), "wikilavalleja_prometheus")

# Pagination caps (per-route; not env-exposed)
PAGINATION_ADMIN_ARTICLES = 20
PAGINATION_ADMIN_MEDIA = 24
PAGINATION_PUBLIC_ARTICLES = 12
PAGINATION_AUDIT_LOGS = 50
PAGINATION_MAX_PUBLIC = 50
PAGINATION_MAX_ADMIN = 100

# Required service flags in production — derived from FLASK_CONFIG.
REQUIRE_REDIS_IN_PRODUCTION = False
REQUIRE_MINIO_IN_PRODUCTION = False


# ---------------------------------------------------------------------------
# Configuration classes
# ---------------------------------------------------------------------------

def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value is not None else default


class Config:
    # Flask core
    SECRET_KEY = _required("SECRET_KEY")
    WTF_CSRF_SECRET_KEY = _env("WTF_CSRF_SECRET_KEY") or SECRET_KEY

    # Database
    SQLALCHEMY_DATABASE_URI = _env("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    if SQLALCHEMY_DATABASE_URI and SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": DB_POOL_RECYCLE,
            "pool_timeout": DB_POOL_TIMEOUT,
            "pool_size": DB_POOL_SIZE,
            "max_overflow": DB_MAX_OVERFLOW,
        }

    # Mail
    MAIL_SERVER = _env("MAIL_SERVER")
    MAIL_PORT = parse_int(_env("MAIL_PORT"), 587)
    MAIL_USE_TLS = parse_bool(_env("MAIL_USE_TLS"), False)
    MAIL_USE_SSL = parse_bool(_env("MAIL_USE_SSL"), False)
    MAIL_USERNAME = _env("MAIL_USERNAME")
    MAIL_PASSWORD = _env("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = _env("MAIL_DEFAULT_SENDER")

    # MinIO
    MINIO_ENDPOINT = _env("MINIO_ENDPOINT")
    MINIO_ACCESS_KEY = _env("MINIO_ACCESS_KEY")
    MINIO_SECRET_KEY = _env("MINIO_SECRET_KEY")
    MINIO_SECURE = parse_bool(_env("MINIO_SECURE"), True)
    MINIO_BUCKET = _env("MINIO_BUCKET_NAME") or MINIO_BUCKET_DEFAULT
    MINIO_PUBLIC_URL = _env("MINIO_PUBLIC_URL")

    # Redis
    REDIS_URL = parse_redis_url(_env("REDIS_URL"))

    # CORS
    CORS_ALLOWED_ORIGINS = parse_cors_origins(_env("CORS_ORIGINS"))

    # Security
    SESSION_COOKIE_HTTPONLY = SESSION_COOKIE_HTTPONLY
    REMEMBER_COOKIE_HTTPONLY = REMEMBER_COOKIE_HTTPONLY
    SESSION_COOKIE_SAMESITE = SESSION_COOKIE_SAMESITE
    MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH
    PERMANENT_SESSION_LIFETIME = PERMANENT_SESSION_LIFETIME

    # Internal tunings exposed for app code
    TWO_FA_CODE_TTL_MINUTES = TWO_FA_CODE_TTL_MINUTES
    TWO_FA_CODE_LENGTH = TWO_FA_CODE_LENGTH
    MAX_2FA_ATTEMPTS = MAX_2FA_ATTEMPTS
    RATELIMIT_LOGIN = RATELIMIT_LOGIN
    RATELIMIT_2FA = RATELIMIT_2FA
    MEDIA_MAX_WIDTH = MEDIA_MAX_WIDTH
    MEDIA_MAX_HEIGHT = MEDIA_MAX_HEIGHT
    MEDIA_WEBP_QUALITY = MEDIA_WEBP_QUALITY
    MEDIA_SMALL_WIDTH = MEDIA_SMALL_WIDTH
    MEDIA_MEDIUM_WIDTH = MEDIA_MEDIUM_WIDTH
    MEDIA_LARGE_WIDTH = MEDIA_LARGE_WIDTH


class DevelopmentConfig(Config):
    DEBUG = True
    SESSION_COOKIE_SECURE = False


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}


# The only 23 environment variables the backend is allowed to read.
CANONICAL_ENV_VARS: tuple[str, ...] = (
    # Flask
    "FLASK_APP",
    "FLASK_ENV",
    "FLASK_DEBUG",
    "FLASK_RUN_HOST",
    "FLASK_RUN_PORT",
    "SECRET_KEY",
    "WTF_CSRF_SECRET_KEY",
    # Database
    "DATABASE_URL",
    # Mail
    "MAIL_SERVER",
    "MAIL_PORT",
    "MAIL_USE_TLS",
    "MAIL_USE_SSL",
    "MAIL_USERNAME",
    "MAIL_PASSWORD",
    "MAIL_DEFAULT_SENDER",
    # MinIO
    "MINIO_ENDPOINT",
    "MINIO_ACCESS_KEY",
    "MINIO_SECRET_KEY",
    "MINIO_SECURE",
    "MINIO_BUCKET_NAME",
    "MINIO_PUBLIC_URL",
    # CORS
    "CORS_ORIGINS",
    # Redis
    "REDIS_URL",
)

# Application-level env vars consumed via os.environ outside of config.py.
# These are CLI-only and never set on the app config.
CLI_ENV_VARS: tuple[str, ...] = (
    "FLASK_APP",
    "FLASK_ENV",
    "FLASK_DEBUG",
    "FLASK_RUN_HOST",
    "FLASK_RUN_PORT",
    "FLASK_CONFIG",
)


def all_allowed_env_vars() -> set[str]:
    """Return the union of canonical config + CLI env vars allowed."""
    return set(CANONICAL_ENV_VARS) | set(CLI_ENV_VARS)
