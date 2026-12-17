"""Starter plans: three plans on sale from the first deployment

Runs once, and only when no plan exists. After that the super admin owns them: they can be edited,
hidden or deleted in the dashboard, and a later deployment never brings them back or resets them.

Revision ID: a9d4c7e2b6f1
Revises: f3b9d1e7a5c2
Create Date: 2026-12-17 00:30:00
"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.guid_type

revision: str = "a9d4c7e2b6f1"
down_revision: Union[str, None] = "f3b9d1e7a5c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

plans = sa.table(
    "plans",
    sa.column("id", app.db.guid_type.GUID()),
    sa.column("name", sa.String),
    sa.column("price", sa.Integer),
    sa.column("credits", sa.Integer),
    sa.column("period_days", sa.Integer),
    sa.column("is_active", sa.Boolean),
    sa.column("sort_order", sa.Integer),
)

# name, price in F CFA, credits per period
STARTER_PLANS = [("Starter", 5_000, 1_500), ("Pro", 12_500, 5_000), ("Business", 30_000, 15_000)]


def upgrade() -> None:
    if op.get_bind().execute(sa.select(sa.func.count()).select_from(plans)).scalar_one():
        return
    op.bulk_insert(
        plans,
        [
            {"id": uuid.uuid4(), "name": name, "price": price, "credits": credits, "period_days": 30, "is_active": True, "sort_order": i * 10}
            for i, (name, price, credits) in enumerate(STARTER_PLANS, start=1)
        ],
    )


def downgrade() -> None:
    # The plans may have been edited or bought since: they are kept.
    pass
