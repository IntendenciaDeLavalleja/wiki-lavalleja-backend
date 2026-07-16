"""Normalize accidental tag display wrappers.

Revision ID: 0008_normalize_tag_labels
Revises: 0007_add_article_birth_date
Create Date: 2026-07-15
"""
import re

from alembic import op
import sqlalchemy as sa


revision = "0008_normalize_tag_labels"
down_revision = "0007_add_article_birth_date"
branch_labels = None
depends_on = None


def _normalize_tag_name(name):
    normalized = (name or "").strip()
    wrapper = re.compile(r"^<\s*tag\s+(.+?)\s*>$", re.IGNORECASE)
    while match := wrapper.match(normalized):
        normalized = match.group(1).strip()
    return normalized


def _slugify(text):
    import unicodedata

    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = re.sub(r"[^a-z0-9\s-]", "", text.lower().strip())
    return re.sub(r"-+", "-", re.sub(r"\s+", "-", text)).strip("-")


def upgrade():
    bind = op.get_bind()
    tags = sa.table("tags", sa.column("id"), sa.column("name"), sa.column("slug"))
    article_tags = sa.table("article_tags", sa.column("article_id"), sa.column("tag_id"))
    rows = bind.execute(sa.select(tags.c.id, tags.c.name, tags.c.slug).order_by(tags.c.id)).mappings().all()

    groups = {}
    for row in rows:
        normalized = _normalize_tag_name(row["name"])
        groups.setdefault(normalized, []).append(row)

    for normalized, group in groups.items():
        if not normalized:
            continue
        canonical = next((row for row in group if row["name"] == normalized), group[0])
        canonical_id = canonical["id"]
        bind.execute(
            tags.update().where(tags.c.id == canonical_id).values(name=normalized, slug=_slugify(normalized))
        )

        for duplicate in group:
            if duplicate["id"] == canonical_id:
                continue
            article_ids = bind.execute(
                sa.select(article_tags.c.article_id).where(article_tags.c.tag_id == duplicate["id"])
            ).scalars().all()
            for article_id in article_ids:
                existing = bind.execute(
                    sa.select(article_tags.c.article_id).where(
                        article_tags.c.article_id == article_id,
                        article_tags.c.tag_id == canonical_id,
                    )
                ).scalar_one_or_none()
                if existing is None:
                    bind.execute(article_tags.insert().values(article_id=article_id, tag_id=canonical_id))
            bind.execute(article_tags.delete().where(article_tags.c.tag_id == duplicate["id"]))
            bind.execute(tags.delete().where(tags.c.id == duplicate["id"]))


def downgrade():
    # Removed duplicate labels cannot be reconstructed safely.
    pass
