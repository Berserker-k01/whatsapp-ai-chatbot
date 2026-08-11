"""
AI integration package.

Everything related to generating AI replies -- the LLM client
wrapper, the system prompt, and the orchestration logic that ties
conversation memory (Phase 2) to a generated reply -- lives here,
isolated from the rest of the app. No other module should import
Google's SDK directly; they go through app.ai.orchestrator instead.
"""
