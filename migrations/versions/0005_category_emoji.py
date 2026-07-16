"""Add persisted category emoji.

Revision ID: 0005_category_emoji
Revises: 0004_add_article_cover_media
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa


revision = "0005_category_emoji"
down_revision = "0004_add_article_cover_media"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "categories",
        sa.Column("emoji", sa.String(length=32), nullable=False, server_default="🗂️"),
    )
    op.execute(
        """
        UPDATE categories
        SET emoji = CASE slug
            WHEN 'independencia' THEN '⚔️'
            WHEN 'fundacion-de-minas' THEN '🏛️'
            WHEN 'literatura' THEN '📖'
            WHEN 'literatura-y-educacion' THEN '🎓'
            ELSE emoji
        END
        """
    )


def downgrade():
    op.drop_column("categories", "emoji")
