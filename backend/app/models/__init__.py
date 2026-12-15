"""
Database models package.

Importing all models here ensures they are registered on
Base.metadata as soon as `app.models` is imported anywhere --
this is what allows Alembic's autogenerate to see every table,
and lets SQLAlchemy resolve string-based relationship references
like "Conversation" and "Message" correctly.
"""

from app.models.account import Account
from app.models.ai_agent import AIAgent, KnowledgeChunk, KnowledgeDocument
from app.models.commerce import Category, Invoice, InvoiceLine, Item, Party, Payment, TaxRate
from app.models.marketing import Campaign, CampaignRecipient, MessageTemplate
from app.models.app_setting import AppSetting
from app.models.business import Business
from app.models.credit_purchase import CreditPurchase
from app.models.credit_transaction import CreditTransaction
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.plan import Plan
from app.models.shared_number import SharedNumberSession
from app.models.user import User

__all__ = [
    "AIAgent", "Campaign", "CampaignRecipient", "Category", "Invoice", "InvoiceLine", "Item", "KnowledgeChunk",
    "KnowledgeDocument", "MessageTemplate", "Party", "Payment", "TaxRate",
   "Account", "AppSetting", "Business", "Conversation", "CreditPurchase", "CreditTransaction", "Message", "Plan", "SharedNumberSession", "User"]
