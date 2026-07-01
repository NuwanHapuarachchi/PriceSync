"""add quantity + price_breaks to price_events

Revision ID: 004_price_event_quantity_breaks
Revises: 003_request_log_exit_ip
Create Date: 2026-07-01

Fixes the unit-vs-bulk price bug: price_events previously stored a single
scalar `price` with no record of what quantity it was priced at, so a
qty-100 distributor price and a qty-1 retail price were compared as if they
were the same thing. `quantity` records what the stored `price` is for
(default 1 = unit price); `price_breaks` keeps the full quantity/price table
when a source page publishes one.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004_price_event_quantity_breaks"
down_revision: Union[str, None] = "003_request_log_exit_ip"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("price_events", sa.Column("quantity", sa.Numeric(12, 4), nullable=True))
    op.add_column("price_events", sa.Column("price_breaks", postgresql.JSONB(), nullable=True))
    op.execute("UPDATE price_events SET quantity = 1 WHERE price IS NOT NULL")


def downgrade() -> None:
    op.drop_column("price_events", "price_breaks")
    op.drop_column("price_events", "quantity")
