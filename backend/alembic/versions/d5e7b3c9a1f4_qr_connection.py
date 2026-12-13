"""QR code connection (Evolution API)

Adds what a business needs to answer on its own WhatsApp linked by QR code:
the Evolution API instance, the secret its webhook carries, the link state,
the linked number, and the dates used for the warm-up limits and the risk
acknowledgement.

Revision ID: d5e7b3c9a1f4
Revises: c4f8a9e1d2b3
Create Date: 2026-12-13 10:30:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d5e7b3c9a1f4"
down_revision: Union[str, None] = "c4f8a9e1d2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("businesses") as batch:
        batch.add_column(sa.Column("evo_instance", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("evo_token", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("evo_state", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("evo_number", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("evo_connected_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("evo_risk_accepted_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_index("ix_businesses_evo_instance", ["evo_instance"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("businesses") as batch:
        batch.drop_index("ix_businesses_evo_instance")
        batch.drop_column("evo_risk_accepted_at")
        batch.drop_column("evo_connected_at")
        batch.drop_column("evo_number")
        batch.drop_column("evo_state")
        batch.drop_column("evo_token")
        batch.drop_column("evo_instance")
