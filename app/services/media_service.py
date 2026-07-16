"""Media service for image upload, processing, and MinIO storage.

Aligned with the proven sample-backend MinIO pattern while preserving
Wiki Lavalleja's image processing pipeline (WebP variants, EXIF correction,
checksum, dimensions, metadata).
"""
from __future__ import annotations

import io
import uuid
import hashlib
from datetime import datetime
from pathlib import PurePosixPath

from flask import current_app
from PIL import Image, ImageOps
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.media_asset import MediaAsset
from app.services.minio_service import minio_service, StorageError
from app.utils.logging_helper import log_activity
from app.config import (
    ALLOWED_MIMES,
    ALLOWED_EXTENSIONS,
    MEDIA_MAX_WIDTH,
    MEDIA_MAX_HEIGHT,
    MEDIA_WEBP_QUALITY,
    MEDIA_SMALL_WIDTH,
    MEDIA_MEDIUM_WIDTH,
    MEDIA_LARGE_WIDTH,
    MAX_CONTENT_LENGTH,
)


class MediaUploadError(ValueError):
    """Raised when an uploaded file fails validation."""
    pass


class MediaService:
    @staticmethod
    def _generate_uuid() -> str:
        return str(uuid.uuid4())

    @staticmethod
    def _get_sha256(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def _detect_mime(file_storage: FileStorage) -> str | None:
        file_storage.seek(0)
        header = file_storage.read(512)
        file_storage.seek(0)
        if header[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if header[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            return "image/webp"
        return file_storage.content_type

    @staticmethod
    def _detect_extension(mime: str) -> str:
        return {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(mime, "bin")

    @staticmethod
    def _process_image(img: Image.Image, max_width: int) -> tuple[bytes, int, int]:
        quality = MEDIA_WEBP_QUALITY

        # Preserve transparency for PNG/WebP sources; otherwise convert to RGB.
        if img.mode not in ("RGBA", "P"):
            img = img.convert("RGB")

        # Correct orientation based on EXIF data.
        img = ImageOps.exif_transpose(img)

        original_w, original_h = img.size
        if original_w > max_width:
            ratio = max_width / original_w
            new_w = max_width
            new_h = int(original_h * ratio)
            img = img.resize((new_w, new_h), Image.LANCZOS)

        buf = io.BytesIO()
        if img.mode in ("RGBA", "P"):
            img.save(buf, format="WEBP", quality=quality, lossless=False)
        else:
            img.save(buf, format="WEBP", quality=quality)
        buf.seek(0)
        data = buf.read()
        return data, img.size[0], img.size[1]

    @staticmethod
    def _sanitize_filename(filename: str | None) -> str:
        if not filename:
            return "upload"
        # Keep only a safe subset of characters to avoid path traversal.
        safe = "".join(c for c in filename if c.isalnum() or c in "._- ")
        return safe.strip() or "upload"

    @staticmethod
    def _validate_file(file_storage: FileStorage) -> tuple[str, bytes]:
        if not file_storage or not file_storage.filename:
            raise MediaUploadError("No se envió ningún archivo.")

        mime = MediaService._detect_mime(file_storage)
        if mime not in ALLOWED_MIMES:
            raise MediaUploadError(
                f"Tipo de archivo no permitido: {mime}. Solo se aceptan JPEG, PNG y WebP."
            )

        ext = MediaService._detect_extension(mime)
        original_name = file_storage.filename
        if "." in original_name:
            provided_ext = original_name.rsplit(".", 1)[-1].lower()
            if provided_ext not in ALLOWED_EXTENSIONS:
                raise MediaUploadError(f"Extensión de archivo no permitida: {provided_ext}")
            if provided_ext != ext and not (provided_ext in {"jpg", "jpeg"} and ext == "jpg"):
                # Extension does not match detected content.
                raise MediaUploadError("La extensión del archivo no coincide con su contenido.")

        file_storage.seek(0)
        original_data = file_storage.read()

        max_size = MAX_CONTENT_LENGTH
        if len(original_data) > max_size:
            raise MediaUploadError(
                f"Archivo demasiado grande. Máximo: {max_size // (1024 * 1024)} MB."
            )

        # Validate image can be opened by Pillow.
        file_storage.seek(0)
        try:
            with Image.open(file_storage) as img:
                img.verify()
        except Exception:
            raise MediaUploadError("Archivo de imagen corrupto o no válido.")

        return mime, original_data

    @staticmethod
    def upload(
        file_storage: FileStorage,
        user,
        alt_text: str | None = None,
        caption: str | None = None,
        credit: str | None = None,
        license: str | None = None,
        source_url: str | None = None,
    ) -> MediaAsset:
        mime, original_data = MediaService._validate_file(file_storage)

        file_storage.seek(0)
        with Image.open(file_storage) as img:
            img = ImageOps.exif_transpose(img)
            original_w, original_h = img.size
            if original_w > MEDIA_MAX_WIDTH or original_h > MEDIA_MAX_WIDTH:
                raise MediaUploadError(f"Dimensiones excesivas. Máximo: {MEDIA_MAX_WIDTH}px por lado.")
            if original_w > MEDIA_MAX_HEIGHT or original_h > MEDIA_MAX_HEIGHT:
                raise MediaUploadError(
                    f"Dimensiones excesivas. Máximo: {MEDIA_MAX_HEIGHT}px por lado."
                )

            media_uuid = MediaService._generate_uuid()
            now = datetime.utcnow()
            date_prefix = f"wiki-media/{now.strftime('%Y/%m')}/{media_uuid}"

            checksum = MediaService._get_sha256(original_data)
            ext = MediaService._detect_extension(mime)

            small_data, sw, sh = MediaService._process_image(
                img.copy(), MEDIA_SMALL_WIDTH
            )
            medium_data, mw, mh = MediaService._process_image(
                img.copy(), MEDIA_MEDIUM_WIDTH
            )
            large_data, lw, lh = MediaService._process_image(
                img.copy(), MEDIA_LARGE_WIDTH
            )

        original_obj = f"{date_prefix}/original.{ext}"
        small_obj = f"{date_prefix}/small.webp"
        medium_obj = f"{date_prefix}/medium.webp"
        large_obj = f"{date_prefix}/large.webp"

        uploaded_objects: list[str] = []
        try:
            for obj_name, data, content_type in [
                (original_obj, original_data, mime),
                (small_obj, small_data, "image/webp"),
                (medium_obj, medium_data, "image/webp"),
                (large_obj, large_data, "image/webp"),
            ]:
                minio_service.put_object(obj_name, data, content_type=content_type)
                uploaded_objects.append(obj_name)
        except StorageError as exc:
            # Rollback partial MinIO uploads on failure.
            for obj_name in uploaded_objects:
                minio_service.remove(obj_name)
            raise MediaUploadError(f"Error al subir la imagen a almacenamiento: {exc}") from exc

        asset = MediaAsset(
            uuid=media_uuid,
            original_filename=MediaService._sanitize_filename(file_storage.filename),
            object_name=original_obj,
            mime_type=mime,
            extension=ext,
            size_bytes=len(original_data),
            width=original_w,
            height=original_h,
            checksum_sha256=checksum,
            original_object=original_obj,
            small_object=small_obj,
            medium_object=medium_obj,
            large_object=large_obj,
            small_width=sw,
            small_height=sh,
            medium_width=mw,
            medium_height=mh,
            large_width=lw,
            large_height=lh,
            alt_text=(alt_text or "").strip() or None,
            caption=(caption or "").strip() or None,
            credit=(credit or "").strip() or None,
            license=(license or "").strip() or None,
            source_url=(source_url or "").strip() or None,
            is_public=True,
            uploaded_by_id=user.id if user else None,
        )
        db.session.add(asset)
        try:
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            for obj_name in uploaded_objects:
                minio_service.remove(obj_name)
            raise MediaUploadError(f"Error al guardar metadatos: {exc}") from exc

        log_activity(action="MEDIA_UPLOAD", details=f"Imagen subida: {asset.uuid}", user=user)
        return asset

    @staticmethod
    def get_by_uuid(media_uuid: str) -> MediaAsset | None:
        return MediaAsset.query.filter_by(uuid=media_uuid, deleted_at=None).first()

    @staticmethod
    def get_by_id(media_id: int) -> MediaAsset | None:
        return MediaAsset.query.filter_by(id=media_id, deleted_at=None).first()

    @staticmethod
    def list_media(q: str | None = None, page: int = 1, per_page: int = 24):
        query = MediaAsset.query.filter(MediaAsset.deleted_at.is_(None))
        if q:
            like = f"%{q}%"
            query = query.filter(
                db.or_(
                    MediaAsset.original_filename.ilike(like),
                    MediaAsset.alt_text.ilike(like),
                    MediaAsset.caption.ilike(like),
                    MediaAsset.credit.ilike(like),
                )
            )
        query = query.order_by(MediaAsset.created_at.desc())
        return query.paginate(page=page, per_page=per_page, error_out=False)

    @staticmethod
    def update_metadata(asset: MediaAsset, data: dict, user) -> MediaAsset:
        if "originalFilename" in data:
            original_filename = (data["originalFilename"] or "").strip()
            if not original_filename:
                raise MediaUploadError(
                    "El nombre de la imagen no puede estar vacío."
                )
            sanitized_filename = MediaService._sanitize_filename(
                original_filename
            )
            if len(sanitized_filename) > 255:
                raise MediaUploadError(
                    "El nombre de la imagen no puede superar 255 caracteres."
                )
            asset.original_filename = sanitized_filename
        if "altText" in data:
            asset.alt_text = (data["altText"] or "").strip() or None
        if "caption" in data:
            asset.caption = (data["caption"] or "").strip() or None
        if "credit" in data:
            asset.credit = (data["credit"] or "").strip() or None
        if "license" in data:
            asset.license = (data["license"] or "").strip() or None
        if "sourceUrl" in data:
            asset.source_url = (data["sourceUrl"] or "").strip() or None
        if "isPublic" in data:
            asset.is_public = bool(data["isPublic"])
        db.session.commit()
        log_activity(action="MEDIA_UPDATE", details=f"Metadatos actualizados: {asset.uuid}", user=user)
        return asset

    @staticmethod
    def check_usage(media_uuid: str) -> list[dict]:
        asset = MediaService.get_by_uuid(media_uuid)
        if not asset:
            return []

        from app.models.article import Article
        from app.models.site_settings import SiteSettings
        usage = []

        articles_with_hero = Article.query.filter_by(hero_media_id=asset.id, deleted_at=None).all()
        for a in articles_with_hero:
            usage.append({"type": "hero", "article_id": a.id, "article_title": a.title, "article_slug": a.slug})

        articles_with_cover = Article.query.filter_by(cover_media_id=asset.id, deleted_at=None).all()
        for article in articles_with_cover:
            usage.append({"type": "cover", "article_id": article.id, "article_title": article.title, "article_slug": article.slug})

        if db.session.get(SiteSettings, 1) and db.session.get(SiteSettings, 1).home_header_media_id == asset.id:
            usage.append({"type": "site_header"})

        articles = Article.query.filter(
            Article.deleted_at.is_(None),
            Article.body_markdown.isnot(None),
        ).all()
        marker = f"media://{media_uuid}"
        for a in articles:
            if marker in (a.body_markdown or ""):
                usage.append({"type": "embedded", "article_id": a.id, "article_title": a.title, "article_slug": a.slug})

        return usage

    @staticmethod
    def soft_delete(asset: MediaAsset, user):
        usage = MediaService.check_usage(asset.uuid)
        if usage:
            raise MediaUploadError("La imagen está en uso y no puede eliminarse.")

        asset.deleted_at = datetime.utcnow()
        db.session.commit()
        log_activity(action="MEDIA_DELETE", details=f"Imagen eliminada: {asset.uuid}", user=user)

    @staticmethod
    def hard_delete(asset: MediaAsset, user):
        """Physically remove from MinIO and database. Restricted to superusers."""
        from app.models.site_settings import SiteSettings

        settings = db.session.get(SiteSettings, 1)
        if settings and settings.home_header_media_id == asset.id:
            settings.home_header_media = None

        objects_to_remove = [
            asset.original_object,
            asset.small_object,
            asset.medium_object,
            asset.large_object,
        ]
        for obj_name in objects_to_remove:
            if obj_name:
                minio_service.remove(obj_name)
        db.session.delete(asset)
        db.session.commit()
        log_activity(action="MEDIA_HARD_DELETE", details=f"Imagen borrada físicamente: {asset.uuid}", user=user)

    @staticmethod
    def get_variant_object(asset: MediaAsset, variant: str) -> str | None:
        variant_map = {
            "small": asset.small_object,
            "medium": asset.medium_object,
            "large": asset.large_object,
            "original": asset.original_object,
        }
        return variant_map.get(variant)

    @staticmethod
    def get_media_content(asset: MediaAsset, variant: str) -> tuple[bytes, str] | None:
        obj_name = MediaService.get_variant_object(asset, variant)
        if not obj_name:
            return None

        content = minio_service.get_file_content(obj_name)
        if content is None:
            return None

        content_type = "image/webp" if variant != "original" else asset.mime_type
        return content, content_type

    @staticmethod
    def resolve_public_url(asset: MediaAsset, variant: str = "large") -> str | None:
        obj_name = MediaService.get_variant_object(asset, variant)
        if not obj_name:
            return None
        return minio_service.url_for(obj_name)
