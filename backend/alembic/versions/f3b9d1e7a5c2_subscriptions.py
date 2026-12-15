"""Subscriptions: plans, monthly plan credits, and subscription purchases

- plans: managed by the super admin (price in F CFA, credits per period, period length).
- businesses: current plan, its credits for the period (they expire), period start and end.
  Existing businesses keep subscription_ends_at NULL: never subscribed, their credits still work.
- credit_purchases: kind ("pack" or "subscription") and the plan bought.

Revision ID: f3b9d1e7a5c2
Revises: e8a2c6d4f1b7
Create Date: 2026-12-15 00:30:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.guid_type

revision: str = "f3b9d1e7a5c2"
down_revision: Union[str, None] = "e8a2c6d4f1b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GUID = app.db.guid_type.GUID


def upgrade() -> None:
    op.create_table(
        "plans",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("period_days", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    with op.batch_alter_table("businesses") as batch:
        batch.add_column(sa.Column("plan_id", GUID(), nullable=True))
        batch.add_column(sa.Column("plan_credits", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("subscription_started_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("subscription_ends_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key("fk_businesses_plan_id_plans", "plans", ["plan_id"], ["id"], ondelete="SET NULL")
    with op.batch_alter_table("credit_purchases") as batch:
        batch.add_column(sa.Column("kind", sa.String(20), nullable=False, server_default="pack"))
        batch.add_column(sa.Column("plan_id", GUID(), nullable=True))
        batch.create_foreign_key("fk_credit_purchases_plan_id_plans", "plans", ["plan_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("credit_purchases") as batch:
        batch.drop_constraint("fk_credit_purchases_plan_id_plans", type_="foreignkey")
        batch.drop_column("plan_id")
        batch.drop_column("kind")
    with op.batch_alter_table("businesses") as batch:
        batch.drop_constraint("fk_businesses_plan_id_plans", type_="foreignkey")
        batch.drop_column("subscription_ends_at")
        batch.drop_column("subscription_started_at")
        batch.drop_column("plan_credits")
        batch.drop_column("plan_id")
    op.drop_table("plans")
