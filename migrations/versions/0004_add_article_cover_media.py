"""Add a separate cover image to articles.

Revision ID: 0004_add_article_cover_media
Revises: 0003_add_media_access_column
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa


revision = "0004_add_article_cover_media"
down_revision = "0003_add_media_access_column"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "articles",
        sa.Column("cover_media_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_articles_cover_media_id",
        "articles",
        "media_assets",
        ["cover_media_id"],
        ["id"],
    )


def downgrade():
    op.drop_constraint("fk_articles_cover_media_id", "articles", type_="foreignkey")
    op.drop_column("articles", "cover_media_id")