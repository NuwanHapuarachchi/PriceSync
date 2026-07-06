"""crawl schedules

Revision ID: 005_crawl_schedules
Revises: 004_price_event_quantity_breaks
Create Date: 2026-07-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005_crawl_schedules"
down_revision: Union[str, None] = "004_price_event_quantity_breaks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crawl_schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "sku_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("skus.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("geo", sa.Text()),
        sa.Column("frequency_type", sa.Text(), nullable=False),
        sa.Column("interval_minutes", sa.Integer()),
        sa.Column("time_of_day", sa.Text()),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        sa.Column("next_run_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index(
        "ix_crawl_schedules_due", "crawl_schedules", ["enabled", "next_run_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_crawl_schedules_due", table_name="crawl_schedules")
    op.drop_table("crawl_schedules")
