"""Singleton settings for public site presentation."""
from datetime import datetime

from app.extensions import db


class SiteSettings(db.Model):
    __tablename__ = "site_settings"

    id = db.Column(db.Integer, primary_key=True)
    home_header_media_id = db.Column(db.Integer, db.ForeignKey("media_assets.id"), nullable=True)
    home_header_media = db.relationship("MediaAsset", foreign_keys=[home_header_media_id])
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
