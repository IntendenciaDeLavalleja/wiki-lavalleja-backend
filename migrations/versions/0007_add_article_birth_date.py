"""Add a separate birth date field to articles.

Revision ID: 0007_add_article_birth_date
Revises: 0006_schema_index_alignment
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa


revision = "0007_add_article_birth_date"
down_revision = "0006_schema_index_alignment"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("articles", sa.Column("birth_date", sa.String(length=20), nullable=True))


def downgrade():
    op.drop_column("articles", "birth_date")