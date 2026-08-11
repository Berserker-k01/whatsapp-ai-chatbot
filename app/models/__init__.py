"""
Database models package.

Importing all models here ensures they are registered on
Base.metadata as soon as `app.models` is imported anywhere --
this is what allows Alembic's autogenerate to see every table,
and lets SQLAlchemy resolve string-based relationship references
like "Conversation" and "Message" correctly.
"""

from app.models.app_setting import AppSetting
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User

__all__ = ["User", "Conversation", "Message", "AppSetting"]
