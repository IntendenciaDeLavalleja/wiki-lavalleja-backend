"""Add media asset access metadata.

Revision ID: 0003_add_media_access_column
Revises: 0002_wiki_content_domain
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa


revision = "0003_add_media_access_column"
down_revision = "0002_wiki_content_domain"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "media_assets",
        sa.Column("users_with_access", sa.String(length=255), nullable=True),
    )


def downgrade():
    op.drop_column("media_assets", "users_with_access")
