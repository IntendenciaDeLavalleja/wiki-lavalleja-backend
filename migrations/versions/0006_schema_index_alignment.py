"""Align model index metadata with the MariaDB schema.

Revision ID: 0006_schema_index_alignment
Revises: 0005_category_emoji
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa


revision = "0006_schema_index_alignment"
down_revision = "0005_category_emoji"
branch_labels = None
depends_on = None


def upgrade():
    # Early schema creation created redundant unique indexes alongside the
    # explicitly named migration indexes. Retain the stable named indexes.
    _drop_index_if_present("email", "users")
    _drop_index_if_present("slug", "categories")
    _drop_index_if_present("slug", "tags")
    _drop_index_if_present("uuid", "media_assets")
    _drop_index_if_present("slug", "articles")


def _drop_index_if_present(index_name, table_name):
    """Make recovery safe when MariaDB has committed prior DDL statements."""
    indexes = sa.inspect(op.get_bind()).get_indexes(table_name)
    if any(index["name"] == index_name for index in indexes):
        op.drop_index(index_name, table_name=table_name)


def downgrade():
    op.create_index("slug", "articles", ["slug"], unique=True)
    op.create_index("uuid", "media_assets", ["uuid"], unique=True)
    op.create_index("slug", "tags", ["slug"], unique=True)
    op.create_index("slug", "categories", ["slug"], unique=True)
    op.create_index("email", "users", ["email"], unique=True)
