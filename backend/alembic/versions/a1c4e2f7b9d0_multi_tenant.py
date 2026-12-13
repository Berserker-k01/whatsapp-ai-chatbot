"""multi-tenant: businesses, accounts, credits

Adds the SaaS tenant model. Existing customers, conversations and
settings are moved into one "Default business" so nothing is lost;
it receives 1000 credits so its WhatsApp bot keeps replying.

Revision ID: a1c4e2f7b9d0
Revises: 8309d33e5767
Create Date: 2026-12-12 12:00:00
"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.guid_type

revision: str = "a1c4e2f7b9d0"
down_revision: Union[str, None] = "8309d33e5767"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GUID = app.db.guid_type.GUID
DEFAULT_BUSINESS_CREDITS = 1000


def upgrade() -> None:
    op.create_table(
        "businesses",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("country", sa.String(2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("language", sa.String(5), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("plan", sa.String(30), nullable=False),
        sa.Column("credits_balance", sa.Integer(), nullable=False),
        sa.Column("whatsapp_phone_number_id", sa.String(64), nullable=True),
        sa.Column("whatsapp_business_account_id", sa.String(64), nullable=True),
        sa.Column("whatsapp_access_token", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_businesses_whatsapp_phone_number_id", "businesses", ["whatsapp_phone_number_id"], unique=True)

    op.create_table(
        "accounts",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("business_id", GUID(), nullable=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_accounts_email", "accounts", ["email"], unique=True)
    op.create_index("ix_accounts_business_id", "accounts", ["business_id"])

    op.create_table(
        "credit_transactions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("business_id", GUID(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(30), nullable=False),
        sa.Column("note", sa.String(255), nullable=True),
        sa.Column("account_id", GUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_credit_transactions_business_id", "credit_transactions", ["business_id"])
    op.create_index("ix_credit_transactions_created_at", "credit_transactions", ["created_at"])

    # ---- Default business holding all pre-existing data ----
    conn = op.get_bind()
    default_id = str(uuid.uuid4())
    conn.execute(
        sa.text(
            "INSERT INTO businesses (id, name, currency, language, timezone, status, plan, credits_balance) "
            "VALUES (:id, 'Default business', 'USD', 'en', 'UTC', 'active', 'free', :credits)"
        ),
        {"id": default_id, "credits": DEFAULT_BUSINESS_CREDITS},
    )
    conn.execute(
        sa.text(
            "INSERT INTO credit_transactions (id, business_id, amount, balance_after, reason, note) "
            "VALUES (:id, :bid, :credits, :credits, 'signup_bonus', 'Migration to multi-tenant')"
        ),
        {"id": str(uuid.uuid4()), "bid": default_id, "credits": DEFAULT_BUSINESS_CREDITS},
    )

    # ---- users: business_id, phone unique per business ----
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("business_id", GUID(), nullable=True))
    conn.execute(sa.text("UPDATE users SET business_id = :bid"), {"bid": default_id})
    op.drop_index("ix_users_phone_number", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.alter_column("business_id", existing_type=GUID(), nullable=False)
        batch.create_foreign_key("fk_users_business_id", "businesses", ["business_id"], ["id"], ondelete="CASCADE")
        batch.create_unique_constraint("uq_users_business_phone", ["business_id", "phone_number"])
    op.create_index("ix_users_phone_number", "users", ["phone_number"])
    op.create_index("ix_users_business_id", "users", ["business_id"])

    # ---- conversations: business_id ----
    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("business_id", GUID(), nullable=True))
    conn.execute(sa.text("UPDATE conversations SET business_id = :bid"), {"bid": default_id})
    with op.batch_alter_table("conversations") as batch:
        batch.alter_column("business_id", existing_type=GUID(), nullable=False)
        batch.create_foreign_key("fk_conversations_business_id", "businesses", ["business_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_conversations_business_id", "conversations", ["business_id"])

    # ---- messages: WhatsApp message id for de-duplication ----
    with op.batch_alter_table("messages") as batch:
        batch.add_column(sa.Column("external_id", sa.String(128), nullable=True))
    op.create_index("ix_messages_external_id", "messages", ["external_id"])

    # ---- app_settings: one value per (business, key) ----
    with op.batch_alter_table("app_settings") as batch:
        batch.add_column(sa.Column("business_id", GUID(), nullable=True))
    conn.execute(sa.text("UPDATE app_settings SET business_id = :bid"), {"bid": default_id})
    op.drop_index("ix_app_settings_key", table_name="app_settings")
    with op.batch_alter_table("app_settings") as batch:
        batch.alter_column("business_id", existing_type=GUID(), nullable=False)
        batch.create_foreign_key("fk_app_settings_business_id", "businesses", ["business_id"], ["id"], ondelete="CASCADE")
        batch.create_unique_constraint("uq_app_settings_business_key", ["business_id", "key"])
    op.create_index("ix_app_settings_key", "app_settings", ["key"])
    op.create_index("ix_app_settings_business_id", "app_settings", ["business_id"])


def downgrade() -> None:
    op.drop_index("ix_app_settings_business_id", table_name="app_settings")
    op.drop_index("ix_app_settings_key", table_name="app_settings")
    with op.batch_alter_table("app_settings") as batch:
        batch.drop_constraint("uq_app_settings_business_key", type_="unique")
        batch.drop_constraint("fk_app_settings_business_id", type_="foreignkey")
        batch.drop_column("business_id")
    op.create_index("ix_app_settings_key", "app_settings", ["key"], unique=True)

    op.drop_index("ix_messages_external_id", table_name="messages")
    with op.batch_alter_table("messages") as batch:
        batch.drop_column("external_id")

    op.drop_index("ix_conversations_business_id", table_name="conversations")
    with op.batch_alter_table("conversations") as batch:
        batch.drop_constraint("fk_conversations_business_id", type_="foreignkey")
        batch.drop_column("business_id")

    op.drop_index("ix_users_business_id", table_name="users")
    op.drop_index("ix_users_phone_number", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("uq_users_business_phone", type_="unique")
        batch.drop_constraint("fk_users_business_id", type_="foreignkey")
        batch.drop_column("business_id")
    op.create_index("ix_users_phone_number", "users", ["phone_number"], unique=True)

    op.drop_table("credit_transactions")
    op.drop_table("accounts")
    op.drop_table("businesses")
