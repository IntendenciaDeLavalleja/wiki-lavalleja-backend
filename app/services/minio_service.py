"""MinIO storage service aligned with the proven sample-backend pattern."""
from __future__ import annotations

import io
import json
import logging
import uuid
from datetime import timedelta
from pathlib import PurePosixPath
from typing import BinaryIO

from flask import current_app
from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)

EXT_BY_MIME = {
    "image/webp": "webp",
    "image/jpeg": "jpg",
    "image/png": "png",
    "application/pdf": "pdf",
}


def _normalize_public_url_base(base_url: str, bucket: str) -> str:
    normalized = (base_url or "").rstrip("/")
    bucket_suffix = f"/{bucket}"
    if normalized.endswith(bucket_suffix):
        return normalized[: -len(bucket_suffix)]
    return normalized


def _public_read_policy(bucket: str) -> str:
    return json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetBucketLocation", "s3:ListBucket"],
                    "Resource": [f"arn:aws:s3:::{bucket}"],
                },
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{bucket}/*"],
                },
            ],
        }
    )


class StorageError(Exception):
    """Base exception for storage operations."""
    pass


class MinioService:
    """Centralized MinIO client initialized from Flask app configuration."""

    def __init__(self, app=None) -> None:
        self.client: Minio | None = None
        self.bucket: str = ""
        self.public_url_base: str = ""
        if app is not None:
            self.init_app(app)

    def init_app(self, app) -> None:
        endpoint = app.config.get("MINIO_ENDPOINT")
        access = app.config.get("MINIO_ACCESS_KEY")
        secret = app.config.get("MINIO_SECRET_KEY")
        secure = bool(app.config.get("MINIO_SECURE", False))
        self.bucket = (
            app.config.get("MINIO_BUCKET")
            or app.config.get("MINIO_BUCKET_NAME")
            or "wikilavalleja-media"
        )

        public_url_base = (
            app.config.get("MINIO_PUBLIC_URL")
            or f"{'https' if secure else 'http'}://{endpoint}"
        ).rstrip("/")
        self.public_url_base = _normalize_public_url_base(public_url_base, self.bucket)

        if not endpoint or not access or not secret:
            logger.warning(
                "MinIO not configured (missing credentials). Storage service disabled."
            )
            return

        try:
            self.client = Minio(
                endpoint,
                access_key=access,
                secret_key=secret,
                secure=secure,
            )
            self._ensure_bucket()
            logger.info("MinIO ready: bucket=%s", self.bucket)
        except Exception as exc:
            logger.warning("MinIO init failed (%s). Continuing without uploads.", exc)
            self.client = None

    def _ensure_bucket(self) -> None:
        if not self.client:
            raise StorageError("MinIO client is not initialized.")
        try:
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
                logger.info("Bucket '%s' created.", self.bucket)
            self.client.set_bucket_policy(self.bucket, _public_read_policy(self.bucket))
            logger.info("Public read policy applied to bucket '%s'.", self.bucket)
        except S3Error as exc:
            logger.error("Error ensuring bucket: %s", exc)
            raise StorageError("Could not initialize storage bucket.") from exc

    def _ext_for(self, mime: str, original_name: str | None) -> str:
        if mime in EXT_BY_MIME:
            return EXT_BY_MIME[mime]
        if original_name and "." in original_name:
            return original_name.rsplit(".", 1)[-1].lower()[:6]
        return "bin"

    def put_object(
        self,
        object_name: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
    ) -> dict:
        """Upload raw bytes to a specific object_name in MinIO."""
        if not self.client:
            raise StorageError("MinIO is not configured.")
        stream = io.BytesIO(data)
        try:
            self.client.put_object(
                self.bucket,
                object_name,
                stream,
                length=len(data),
                content_type=content_type,
            )
        except Exception as exc:
            raise StorageError(f"S3 error: {exc}") from exc
        return {
            "object_name": object_name,
            "bucket": self.bucket,
            "public_url": self.url_for(object_name),
            "size": len(data),
        }

    def upload_bytes(
        self,
        data: bytes,
        mime: str,
        *,
        prefix: str = "uploads",
        original_name: str | None = None,
    ) -> dict:
        """Upload raw bytes to MinIO and return metadata.

        Generates the object name automatically under the given prefix.
        """
        if not self.client:
            raise StorageError("MinIO is not configured.")
        ext = self._ext_for(mime, original_name)
        object_name = str(PurePosixPath(prefix) / f"{uuid.uuid4().hex}.{ext}")
        return self.put_object(object_name, data, content_type=mime)

    def upload_stream(
        self,
        stream: BinaryIO,
        mime: str,
        *,
        prefix: str = "uploads",
        original_name: str | None = None,
    ) -> dict:
        """Upload a binary stream to MinIO. Reads stream into memory."""
        data = stream.read()
        return self.upload_bytes(
            data,
            mime,
            prefix=prefix,
            original_name=original_name,
        )

    def url_for(self, object_name: str) -> str:
        """Build a public URL for an object name."""
        return f"{self.public_url_base}/{self.bucket}/{object_name}"

    def remove(self, object_name: str) -> bool:
        """Remove an object from MinIO. Returns True on success."""
        if not self.client:
            return False
        try:
            self.client.remove_object(self.bucket, object_name)
            logger.info("Removed object: %s", object_name)
            return True
        except Exception as exc:
            logger.warning("MinIO remove failed: %s", exc)
            return False

    def get_file_content(self, object_key: str) -> bytes | None:
        """Fetch raw bytes for an object from MinIO."""
        if not self.client:
            raise StorageError("Storage service not initialized.")
        try:
            response = self.client.get_object(self.bucket, object_key)
            return response.read()
        except Exception as exc:
            logger.error("MinIO get error: %s", exc)
            return None

    def get_presigned_url(self, object_key: str, expires_in_seconds: int | None = None) -> str:
        """Generate a temporary presigned URL as fallback."""
        if not self.client:
            raise StorageError("Storage service not initialized.")
        if expires_in_seconds is None:
            from app.config import MINIO_PRESIGNED_EXPIRY_SECONDS
            expires_in_seconds = MINIO_PRESIGNED_EXPIRY_SECONDS
        try:
            return self.client.get_presigned_url(
                "GET",
                self.bucket,
                object_key,
                expires=timedelta(seconds=expires_in_seconds),
            )
        except S3Error as exc:
            logger.error("MinIO presigned URL error: %s", exc)
            raise StorageError("Could not generate presigned URL.") from exc


# Global instance initialized in app factory.
minio_service = MinioService()
