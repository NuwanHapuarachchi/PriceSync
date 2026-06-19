"""add exit_ip to request_logs

Revision ID: 003_request_log_exit_ip
Revises: 002_our_price_cascades
Create Date: 2026-06-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_request_log_exit_ip"
down_revision: Union[str, None] = "002_our_price_cascades"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("request_logs", sa.Column("exit_ip", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("request_logs", "exit_ip")
