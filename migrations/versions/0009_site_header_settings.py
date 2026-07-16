"""Add persisted public header settings.

Revision ID: 0009_site_header_settings
Revises: 0008_normalize_tag_labels
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa


revision = "0009_site_header_settings"
down_revision = "0008_normalize_tag_labels"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "site_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("home_header_media_id", sa.Integer(), sa.ForeignKey("media_assets.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("site_settings")
