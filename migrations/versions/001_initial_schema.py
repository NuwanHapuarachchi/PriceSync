"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-06-10
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    op.create_table(
        "skus",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("internal_sku", sa.Text(), nullable=False),
        sa.Column("product_name", sa.Text()),
        sa.Column("target_geos", postgresql.ARRAY(sa.String())),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "competitor_urls",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id", ondelete="CASCADE")),
        sa.Column("domain", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("geo", sa.Text()),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "price_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id")),
        sa.Column("competitor_url_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("competitor_urls.id")),
        sa.Column("domain", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("price", sa.Numeric(12, 4)),
        sa.Column("currency", sa.Text()),
        sa.Column("price_usd", sa.Numeric(12, 4)),
        sa.Column("stock_status", sa.Text()),
        sa.Column("shipping_cost", sa.Numeric(12, 4)),
        sa.Column("total_landed", sa.Numeric(12, 4)),
        sa.Column("geo", sa.Text()),
        sa.Column("confidence", sa.Numeric(4, 3)),
        sa.Column("screenshot_s3", sa.Text()),
        sa.Column("tier_used", sa.SmallInteger()),
        sa.Column("proxy_type", sa.Text()),
        sa.Column("scraped_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_price_events_sku_scraped", "price_events", ["sku_id", "scraped_at"])

    op.create_table(
        "request_logs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id")),
        sa.Column("competitor_url_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("competitor_urls.id")),
        sa.Column("domain", sa.Text(), nullable=False),
        sa.Column("page_type", sa.SmallInteger()),
        sa.Column("proxy_type", sa.Text()),
        sa.Column("geo_country_code", sa.Text()),
        sa.Column("session_id", sa.Text()),
        sa.Column("session_request_n", sa.Integer()),
        sa.Column("session_age_minutes", sa.Numeric()),
        sa.Column("http_status", sa.SmallInteger()),
        sa.Column("captcha_signal", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("load_time_ms", sa.Integer()),
        sa.Column("response_size_bytes", sa.Integer()),
        sa.Column("extraction_success", sa.Boolean(), nullable=False),
        sa.Column("error_type", sa.Text()),
        sa.Column("tier_used", sa.SmallInteger()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_request_logs_domain_proxy", "request_logs", ["domain", "proxy_type", "created_at"])

    op.create_table(
        "ml_routing_decisions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("request_log_id", sa.BigInteger(), sa.ForeignKey("request_logs.id")),
        sa.Column("block_risk", sa.Numeric(5, 4)),
        sa.Column("action", sa.Text()),
        sa.Column("proxy_type", sa.Text()),
        sa.Column("model_version", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("skus.id")),
        sa.Column("alert_type", sa.Text(), nullable=False),
        sa.Column("domain", sa.Text()),
        sa.Column("our_price", sa.Numeric(12, 4)),
        sa.Column("competitor_price", sa.Numeric(12, 4)),
        sa.Column("diff_pct", sa.Numeric(6, 2)),
        sa.Column("dismissed", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("alerts")
    op.drop_table("ml_routing_decisions")
    op.drop_index("ix_request_logs_domain_proxy", table_name="request_logs")
    op.drop_table("request_logs")
    op.drop_index("ix_price_events_sku_scraped", table_name="price_events")
    op.drop_table("price_events")
    op.drop_table("competitor_urls")
    op.drop_table("skus")
