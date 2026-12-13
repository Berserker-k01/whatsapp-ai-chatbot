"""
WhatsApp Cloud API integration package.

Everything related to talking to Meta's Graph API -- webhook
verification, incoming payload parsing, event handling, and
outgoing message sending -- lives in this package, isolated from
the rest of the app. No other module should import from Meta's
API directly; they go through app.whatsapp.sender instead.
"""
