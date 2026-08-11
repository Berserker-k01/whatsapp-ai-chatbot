"""
Shared enums and constants.

MessageRole is defined here (rather than inside the Message model)
because it's a cross-cutting concept: the ORM model, Pydantic
schemas, and the future AI orchestration layer (Phase 4+) will all
need to reference the same set of roles.
"""

import enum


class MessageRole(str, enum.Enum):
    """
    Who authored a given message in a conversation.

    Storing 'system' as an option now (even though no AI model is
    integrated yet) means the memory system can already hold system
    prompts / instructions alongside user and assistant turns, ready
    for Phase 5 AI integration without a schema change later.
    """

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
