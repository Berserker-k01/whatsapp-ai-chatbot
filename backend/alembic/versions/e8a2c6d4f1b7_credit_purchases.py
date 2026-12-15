"""Credit purchases (Tchin)

One row per online checkout: the pack (credits and price in F CFA), Tchin's payment token,
its status, and what Tchin reports once paid (method, amount paid, fee, net).

Revision ID: e8a2c6d4f1b7
Revises: d5e7b3c9a1f4
Create Date: 2026-12-14 09:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.guid_type

revision: str = "e8a2c6d4f1b7"
down_revision: Union[str, None] = "d5e7b3c9a1f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GUID = app.db.guid_type.GUID


def upgrade() -> None:
    op.create_table(
        "credit_purchases",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("business_id", GUID(), sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_id", GUID(), sa.ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("token", sa.String(64), nullable=True),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("env", sa.String(8), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("method", sa.String(40), nullable=True),
        sa.Column("paid_amount", sa.Integer(), nullable=True),
        sa.Column("fee", sa.Integer(), nullable=True),
        sa.Column("net", sa.Integer(), nullable=True),
        sa.Column("fail_reason", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_credit_purchases_business_id", "credit_purchases", ["business_id"])
    op.create_index("ix_credit_purchases_token", "credit_purchases", ["token"], unique=True)
    op.create_index("ix_credit_purchases_status", "credit_purchases", ["status"])
    op.create_index("ix_credit_purchases_created_at", "credit_purchases", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_credit_purchases_created_at", table_name="credit_purchases")
    op.drop_index("ix_credit_purchases_status", table_name="credit_purchases")
    op.drop_index("ix_credit_purchases_token", table_name="credit_purchases")
    op.drop_index("ix_credit_purchases_business_id", table_name="credit_purchases")
    op.drop_table("credit_purchases")
