"""business modules: commerce, marketing, AI agents, knowledge, handoff

Adds billing/inventory (categories, tax rates, parties, items, invoices,
invoice lines, payments), WhatsApp marketing (templates, campaigns,
recipients), AI agents with a document knowledge base, richer contacts,
and the conversation fields used by human handoff and long-term memory.

Revision ID: b7d3f1a2c8e4
Revises: a1c4e2f7b9d0
Create Date: 2026-12-12 18:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.guid_type

revision: str = "b7d3f1a2c8e4"
down_revision: Union[str, None] = "a1c4e2f7b9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GUID = app.db.guid_type.GUID
MONEY = sa.Numeric(18, 4)
QTY = sa.Numeric(18, 3)
RATE = sa.Numeric(7, 4)


def _id() -> sa.Column:
    return sa.Column("id", GUID(), primary_key=True, nullable=False)


def _business() -> list:
    return [
        sa.Column("business_id", GUID(), sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False),
    ]


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _index_business(table: str) -> None:
    op.create_index(f"ix_{table}_business_id", table, ["business_id"])


def upgrade() -> None:
    # --- commerce -----------------------------------------------------------
    op.create_table(
        "categories", _id(), *_business(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        _created(),
    )
    _index_business("categories")

    op.create_table(
        "tax_rates", _id(), *_business(),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("rate", RATE, nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        _created(),
    )
    _index_business("tax_rates")

    op.create_table(
        "parties", _id(), *_business(),
        sa.Column("kind", sa.String(10), nullable=False, server_default="customer"),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("phone", sa.String(30), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("tax_id", sa.String(60), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("opening_balance", MONEY, nullable=False, server_default="0"),
        _created(),
    )
    _index_business("parties")
    op.create_index("ix_parties_phone", "parties", ["phone"])

    op.create_table(
        "items", _id(), *_business(),
        sa.Column("category_id", GUID(), sa.ForeignKey("categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("tax_rate_id", GUID(), sa.ForeignKey("tax_rates.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.String(10), nullable=False, server_default="product"),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("sku", sa.String(60), nullable=True),
        sa.Column("unit", sa.String(20), nullable=False, server_default="pcs"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sale_price", MONEY, nullable=False, server_default="0"),
        sa.Column("purchase_price", MONEY, nullable=False, server_default="0"),
        sa.Column("stock_quantity", QTY, nullable=False, server_default="0"),
        sa.Column("low_stock_threshold", QTY, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        _created(),
    )
    _index_business("items")

    op.create_table(
        "invoices", _id(), *_business(),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("number", sa.String(30), nullable=False),
        sa.Column("party_id", GUID(), sa.ForeignKey("parties.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(15), nullable=False, server_default="draft"),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("subtotal", MONEY, nullable=False, server_default="0"),
        sa.Column("tax_total", MONEY, nullable=False, server_default="0"),
        sa.Column("total", MONEY, nullable=False, server_default="0"),
        sa.Column("amount_paid", MONEY, nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
        sa.UniqueConstraint("business_id", "kind", "number", name="uq_invoices_business_kind_number"),
    )
    _index_business("invoices")
    op.create_index("ix_invoices_party_id", "invoices", ["party_id"])
    op.create_index("ix_invoices_issue_date", "invoices", ["issue_date"])

    op.create_table(
        "invoice_lines", _id(),
        sa.Column("invoice_id", GUID(), sa.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", GUID(), sa.ForeignKey("items.id", ondelete="SET NULL"), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("description", sa.String(255), nullable=False),
        sa.Column("quantity", QTY, nullable=False),
        sa.Column("unit_price", MONEY, nullable=False),
        sa.Column("tax_rate", RATE, nullable=False, server_default="0"),
        sa.Column("unit_cost", MONEY, nullable=False, server_default="0"),
        sa.Column("line_subtotal", MONEY, nullable=False),
        sa.Column("line_tax", MONEY, nullable=False),
        sa.Column("line_total", MONEY, nullable=False),
    )
    op.create_index("ix_invoice_lines_invoice_id", "invoice_lines", ["invoice_id"])
    op.create_index("ix_invoice_lines_item_id", "invoice_lines", ["item_id"])

    op.create_table(
        "payments", _id(),
        sa.Column("invoice_id", GUID(), sa.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("method", sa.String(30), nullable=False, server_default="cash"),
        sa.Column("note", sa.String(255), nullable=True),
        _created(),
    )
    op.create_index("ix_payments_invoice_id", "payments", ["invoice_id"])

    # --- AI agents & knowledge ---------------------------------------------
    op.create_table(
        "ai_agents", _id(), *_business(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("model", sa.String(80), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("use_knowledge", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("use_catalog", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("handoff_keywords", sa.String(255), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        _created(),
    )
    _index_business("ai_agents")

    op.create_table(
        "knowledge_documents", _id(), *_business(),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="processing"),
        sa.Column("error", sa.String(255), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("char_count", sa.Integer(), nullable=False, server_default="0"),
        _created(),
    )
    _index_business("knowledge_documents")

    op.create_table(
        "knowledge_chunks", _id(),
        sa.Column("document_id", GUID(), sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False),
        *_business(),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", sa.Text(), nullable=False),
    )
    op.create_index("ix_knowledge_chunks_document_id", "knowledge_chunks", ["document_id"])
    _index_business("knowledge_chunks")

    # --- marketing ------------------------------------------------------------
    op.create_table(
        "message_templates", _id(), *_business(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("category", sa.String(20), nullable=False, server_default="MARKETING"),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("header", sa.String(60), nullable=True),
        sa.Column("footer", sa.String(60), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("meta_template_id", sa.String(64), nullable=True),
        sa.Column("rejection_reason", sa.String(255), nullable=True),
        _created(),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    _index_business("message_templates")

    op.create_table(
        "campaigns", _id(), *_business(),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("template_id", GUID(), sa.ForeignKey("message_templates.id", ondelete="SET NULL"), nullable=True),
        sa.Column("audience_tag", sa.String(60), nullable=True),
        sa.Column("variables", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(15), nullable=False, server_default="draft"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
    )
    _index_business("campaigns")

    op.create_table(
        "campaign_recipients", _id(),
        sa.Column("campaign_id", GUID(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("phone_number", sa.String(20), nullable=False),
        sa.Column("name", sa.String(150), nullable=True),
        sa.Column("status", sa.String(12), nullable=False, server_default="pending"),
        sa.Column("wamid", sa.String(128), nullable=True),
        sa.Column("error", sa.String(255), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_campaign_recipients_campaign_id", "campaign_recipients", ["campaign_id"])
    op.create_index("ix_campaign_recipients_wamid", "campaign_recipients", ["wamid"])

    # --- existing tables ------------------------------------------------------
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("email", sa.String(255), nullable=True))
        batch.add_column(sa.Column("tags", sa.String(255), nullable=True))
        batch.add_column(sa.Column("marketing_opt_in", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("notes", sa.Text(), nullable=True))

    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("mode", sa.String(10), nullable=False, server_default="ai"))
        batch.add_column(sa.Column("assigned_account_id", GUID(), nullable=True))
        batch.add_column(sa.Column("ai_agent_id", GUID(), nullable=True))
        batch.add_column(sa.Column("handoff_reason", sa.String(255), nullable=True))
        batch.add_column(sa.Column("summary", sa.Text(), nullable=True))
        batch.add_column(sa.Column("summarized_count", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key("fk_conversations_assigned_account", "accounts", ["assigned_account_id"], ["id"], ondelete="SET NULL")
        batch.create_foreign_key("fk_conversations_ai_agent", "ai_agents", ["ai_agent_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_conversations_assigned_account_id", ["assigned_account_id"])
        batch.create_index("ix_conversations_last_message_at", ["last_message_at"])

    with op.batch_alter_table("messages") as batch:
        batch.add_column(sa.Column("author_account_id", GUID(), nullable=True))
        batch.create_foreign_key("fk_messages_author_account", "accounts", ["author_account_id"], ["id"], ondelete="SET NULL")

    # Backfill last_message_at so the inbox can sort existing conversations.
    op.execute(
        "UPDATE conversations SET last_message_at = "
        "(SELECT MAX(m.created_at) FROM messages m WHERE m.conversation_id = conversations.id)"
    )


def downgrade() -> None:
    with op.batch_alter_table("messages") as batch:
        batch.drop_constraint("fk_messages_author_account", type_="foreignkey")
        batch.drop_column("author_account_id")

    with op.batch_alter_table("conversations") as batch:
        batch.drop_index("ix_conversations_last_message_at")
        batch.drop_index("ix_conversations_assigned_account_id")
        batch.drop_constraint("fk_conversations_ai_agent", type_="foreignkey")
        batch.drop_constraint("fk_conversations_assigned_account", type_="foreignkey")
        for col in ("last_message_at", "summarized_count", "summary", "handoff_reason", "ai_agent_id", "assigned_account_id", "mode"):
            batch.drop_column(col)

    with op.batch_alter_table("users") as batch:
        for col in ("notes", "marketing_opt_in", "tags", "email"):
            batch.drop_column(col)

    for table in (
        "campaign_recipients", "campaigns", "message_templates",
        "knowledge_chunks", "knowledge_documents", "ai_agents",
        "payments", "invoice_lines", "invoices", "items", "parties", "tax_rates", "categories",
    ):
        op.drop_table(table)
