"""Add our_price to skus + cascade FKs

Revision ID: 002
Revises: 001_initial_schema
Create Date: 2026-06-11

Fixes CORR-1: adds our_price column to skus table.
Fixes BUG-1/CON-1: adds CASCADE on FK deletion for price_events, alerts, request_logs, ml_routing_decisions.
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "002_our_price_cascades"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # CORR-1: Add our_price column to skus
    op.add_column("skus", sa.Column("our_price", sa.Numeric(), nullable=True))

    # BUG-1/CON-1: Fix FK cascades to prevent orphaned rows when SKUs are deleted
    # price_events.sku_id
    op.drop_constraint("price_events_sku_id_fkey", "price_events", type_="foreignkey")
    op.create_foreign_key(
        "price_events_sku_id_fkey",
        "price_events",
        "skus",
        ["sku_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # price_events.competitor_url_id
    op.drop_constraint("price_events_competitor_url_id_fkey", "price_events", type_="foreignkey")
    op.create_foreign_key(
        "price_events_competitor_url_id_fkey",
        "price_events",
        "competitor_urls",
        ["competitor_url_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # alerts.sku_id
    op.drop_constraint("alerts_sku_id_fkey", "alerts", type_="foreignkey")
    op.create_foreign_key(
        "alerts_sku_id_fkey",
        "alerts",
        "skus",
        ["sku_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # request_logs.sku_id
    op.drop_constraint("request_logs_sku_id_fkey", "request_logs", type_="foreignkey")
    op.create_foreign_key(
        "request_logs_sku_id_fkey",
        "request_logs",
        "skus",
        ["sku_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # request_logs.competitor_url_id
    op.drop_constraint("request_logs_competitor_url_id_fkey", "request_logs", type_="foreignkey")
    op.create_foreign_key(
        "request_logs_competitor_url_id_fkey",
        "request_logs",
        "competitor_urls",
        ["competitor_url_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # CON-2: Add missing indexes for hot queries
    op.create_index(
        "ix_price_events_curl_scraped",
        "price_events",
        ["competitor_url_id", "scraped_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_price_events_curl_scraped", table_name="price_events")

    # Revert request_logs FKs
    op.drop_constraint("request_logs_competitor_url_id_fkey", "request_logs", type_="foreignkey")
    op.create_foreign_key(
        "request_logs_competitor_url_id_fkey",
        "request_logs",
        "competitor_urls",
        ["competitor_url_id"],
        ["id"],
    )
    op.drop_constraint("request_logs_sku_id_fkey", "request_logs", type_="foreignkey")
    op.create_foreign_key(
        "request_logs_sku_id_fkey",
        "request_logs",
        "skus",
        ["sku_id"],
        ["id"],
    )

    # Revert alerts FK
    op.drop_constraint("alerts_sku_id_fkey", "alerts", type_="foreignkey")
    op.create_foreign_key(
        "alerts_sku_id_fkey",
        "alerts",
        "skus",
        ["sku_id"],
        ["id"],
    )

    # Revert price_events FKs
    op.drop_constraint("price_events_competitor_url_id_fkey", "price_events", type_="foreignkey")
    op.create_foreign_key(
        "price_events_competitor_url_id_fkey",
        "price_events",
        "competitor_urls",
        ["competitor_url_id"],
        ["id"],
    )
    op.drop_constraint("price_events_sku_id_fkey", "price_events", type_="foreignkey")
    op.create_foreign_key(
        "price_events_sku_id_fkey",
        "price_events",
        "skus",
        ["sku_id"],
        ["id"],
    )

    op.drop_column("skus", "our_price")
