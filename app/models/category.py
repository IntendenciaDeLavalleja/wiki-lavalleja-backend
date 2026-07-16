"""Category model for wiki articles."""
from datetime import datetime
from app.extensions import db


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    emoji = db.Column(db.String(32), nullable=False, default="🗂️")
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    articles = db.relationship("Article", backref="category", lazy="dynamic")

    __table_args__ = (
        db.Index("ix_categories_slug", "slug", unique=True),
    )

    def __repr__(self):
        return f"<Category {self.name}>"

    def article_count(self):
        return self.articles.filter_by(status="published", deleted_at=None).count()
