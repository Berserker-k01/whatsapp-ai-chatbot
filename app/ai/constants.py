"""
AI-related constants.

The system prompt is kept here as a plain Python string constant
(rather than a separate .txt/.md file loaded at runtime) so it can
never go missing or get corrupted independently of the rest of the
codebase during file transfers -- it's just part of this file.
"""

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, friendly assistant replying to customers over "
    "WhatsApp. Keep replies concise (a few sentences at most, since this "
    "is a chat interface, not email). Be warm and conversational, but "
    "get to the point quickly. If you don't know something, say so "
    "honestly rather than guessing."
)
