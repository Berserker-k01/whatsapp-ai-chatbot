"""shared Wasell number and Embedded Signup

Adds each business's code for the shared number, the details Embedded
Signup stores about a connected number, and the table remembering which
business each customer is talking to on the shared number.

Backfill: every business gets a code derived from its name, and every
existing customer of a business without its own number is pointed at the
business they wrote to most recently, so nobody is asked for a code after
the upgrade.

Revision ID: c4f8a9e1d2b3
Revises: b7d3f1a2c8e4
Create Date: 2026-12-12 20:00:00
"""

import re
import unicodedata
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.guid_type

revision: str = "c4f8a9e1d2b3"
down_revision: Union[str, None] = "b7d3f1a2c8e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GUID = app.db.guid_type.GUID


def _code(name: str, taken: set) -> str:
    ascii_name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().upper()
    base = re.sub(r"[^A-Z0-9]", "", ascii_name)[:8]
    if len(base) < 3:
        base = (base + "BIZ")[:3]
    n = 1
    while True:
        candidate = base if n == 1 else f"{base}{n}"
        if candidate not in taken:
            taken.add(candidate)
            return candidate
        n += 1


def upgrade() -> None:
    with op.batch_alter_table("businesses") as batch:
        batch.add_column(sa.Column("whatsapp_display_number", sa.String(32), nullable=True))
        batch.add_column(sa.Column("whatsapp_verified_name", sa.String(150), nullable=True))
        batch.add_column(sa.Column("whatsapp_pin", sa.String(6), nullable=True))
        batch.add_column(sa.Column("wa_code", sa.String(20), nullable=True))
        batch.create_index("ix_businesses_wa_code", ["wa_code"], unique=True)

    op.create_table(
        "shared_number_sessions",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("phone_number", sa.String(32), nullable=False),
        sa.Column("business_id", GUID(), sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_shared_number_sessions_phone_number", "shared_number_sessions", ["phone_number"], unique=True)
    op.create_index("ix_shared_number_sessions_business_id", "shared_number_sessions", ["business_id"])

    bind = op.get_bind()
    taken: set = set()
    for business_id, name in bind.execute(sa.text("SELECT id, name FROM businesses ORDER BY created_at")).fetchall():
        bind.execute(sa.text("UPDATE businesses SET wa_code = :code WHERE id = :id"), {"code": _code(name, taken), "id": business_id})

    # Latest business each phone wrote to, among businesses on the shared number.
    rows = bind.execute(
        sa.text(
            """
            SELECT u.phone_number, u.business_id, MAX(COALESCE(c.last_message_at, c.updated_at, u.updated_at)) AS seen
            FROM users u
            JOIN businesses b ON b.id = u.business_id
            LEFT JOIN conversations c ON c.user_id = u.id
            WHERE b.whatsapp_phone_number_id IS NULL
            GROUP BY u.phone_number, u.business_id
            """
        )
    ).fetchall()
    latest: dict = {}
    for phone, business_id, seen in rows:
        key = str(seen or "")
        if phone not in latest or key > latest[phone][1]:
            latest[phone] = (business_id, key)
    now = datetime.now(timezone.utc)
    for phone, (business_id, _) in latest.items():
        bind.execute(
            sa.text("INSERT INTO shared_number_sessions (id, phone_number, business_id, updated_at) VALUES (:id, :phone, :b, :now)"),
            {"id": str(uuid.uuid4()), "phone": phone, "b": business_id, "now": now},
        )


def downgrade() -> None:
    op.drop_index("ix_shared_number_sessions_business_id", table_name="shared_number_sessions")
    op.drop_index("ix_shared_number_sessions_phone_number", table_name="shared_number_sessions")
    op.drop_table("shared_number_sessions")
    with op.batch_alter_table("businesses") as batch:
        batch.drop_index("ix_businesses_wa_code")
        batch.drop_column("wa_code")
        batch.drop_column("whatsapp_pin")
        batch.drop_column("whatsapp_verified_name")
        batch.drop_column("whatsapp_display_number")
