"""Public-site presentation settings."""
from app.extensions import db
from app.models.media_asset import MediaAsset
from app.models.site_settings import SiteSettings
from app.utils.logging_helper import log_activity


class SiteSettingsService:
    @staticmethod
    def get() -> SiteSettings | None:
        return db.session.get(SiteSettings, 1)

    @staticmethod
    def set_home_header_media(media_id: int | None, user=None) -> SiteSettings:
        settings = SiteSettingsService.get()
        if settings is None:
            settings = SiteSettings(id=1)
            db.session.add(settings)

        if media_id is None:
            settings.home_header_media = None
        else:
            asset = db.session.get(MediaAsset, media_id)
            if not asset or asset.deleted_at is not None:
                raise ValueError("La imagen seleccionada no existe.")
            if not asset.is_public:
                raise ValueError("La imagen del header debe ser pública.")
            settings.home_header_media = asset

        db.session.commit()
        log_activity(action="SITE_HEADER_UPDATE", details="Imagen del header actualizada", user=user)
        return settings

    @staticmethod
    def serialize(settings: SiteSettings | None) -> dict:
        media = settings.home_header_media if settings else None
        if not media or media.deleted_at is not None:
            return {"headerMedia": None, "headerImage": None, "headerImageAlt": ""}
        return {
            "headerMedia": {
                "id": media.id,
                "uuid": media.uuid,
                "alt": media.alt_text or "",
                "caption": media.caption or "",
            },
            "headerImage": f"/api/v1/media/{media.uuid}/content/large",
            "headerImageAlt": media.alt_text or "",
        }
