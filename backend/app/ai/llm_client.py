"""
Gemini LLM client.

Thin wrapper around Google's google-genai SDK (the current officially
recommended Python library for the Gemini API, replacing the older
google-generativeai package). Converts our internal
{"role": "user"/"assistant"/"system", "content": ...} message format
into the Content/Part objects Gemini expects, and retries on
transient failures.
"""

import logging
from typing import Dict, List

from google import genai
from google.genai import types
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.ai.constants import DEFAULT_SYSTEM_PROMPT
from app.ai.exceptions import AIGenerationError
from app.config.settings import get_settings

logger = logging.getLogger("app.ai.llm_client")
settings = get_settings()

# Retry only on transient/server-side failures, not on bad-request-style
# errors where retrying the same input would just fail again.
_RETRYABLE_EXCEPTIONS = (TimeoutError, ConnectionError)


def _retry_on_transient_errors():
    return retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
    )


class GeminiClient:
    """Wraps Gemini API calls for generating a single conversational reply."""

    def __init__(self) -> None:
        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._model = settings.gemini_model

    @staticmethod
    def _to_gemini_contents(history: List[Dict[str, str]]) -> List[types.Content]:
        """
        Converts our {"role": ..., "content": ...} history into Gemini's
        Content objects. Gemini uses "model" (not "assistant") for the
        AI's own turns, and has no "system" role -- system-level
        instructions are passed separately via system_instruction, so
        any "system" entries in history are skipped here.
        """
        contents: List[types.Content] = []
        for turn in history:
            role = turn.get("role")
            text = turn.get("content", "")
            if role == "system" or not text:
                continue
            gemini_role = "model" if role == "assistant" else "user"
            contents.append(types.Content(role=gemini_role, parts=[types.Part(text=text)]))
        return contents

    @_retry_on_transient_errors()
    async def generate_reply(
        self,
        history: List[Dict[str, str]],
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        model_override: str = "",
        temperature: float = 0.7,
        max_output_tokens: int = 512,
    ) -> str:
        """
        Generates a single reply given the conversation history so far.

        `model_override`, `temperature`, and `max_output_tokens`, when
        given, come from dashboard-editable settings (Phase 5) instead
        of hardcoded defaults.
        """
        contents = self._to_gemini_contents(history)
        if not contents:
            raise AIGenerationError(message="Cannot generate a reply from empty conversation history.")

        model_to_use = model_override or self._model

        try:
            response = await self._client.aio.models.generate_content(
                model=model_to_use,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                ),
            )
        except Exception as exc:
            logger.exception("Gemini API call failed.")
            raise AIGenerationError(message="Gemini API call failed.", details={"error": str(exc)}) from exc

        reply_text = getattr(response, "text", None)
        if not reply_text:
            raise AIGenerationError(message="Gemini returned an empty response.")

        return reply_text.strip()

    # ---- Retrieval (RAG) and memory helpers ----

    EMBED_BATCH = 100
    EMBED_DIMENSIONS = 768

    @_retry_on_transient_errors()
    async def _embed_batch(self, texts: List[str], task_type: str) -> List[List[float]]:
        response = await self._client.aio.models.embed_content(
            model=settings.gemini_embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=self.EMBED_DIMENSIONS),
        )
        return [list(e.values) for e in response.embeddings]

    async def embed(self, texts: List[str], task_type: str = "RETRIEVAL_DOCUMENT") -> List[List[float]]:
        """Embeds texts in batches. task_type is RETRIEVAL_DOCUMENT for chunks, RETRIEVAL_QUERY for questions."""
        vectors: List[List[float]] = []
        try:
            for start in range(0, len(texts), self.EMBED_BATCH):
                vectors.extend(await self._embed_batch(texts[start : start + self.EMBED_BATCH], task_type))
        except Exception as exc:
            logger.exception("Gemini embedding call failed.")
            raise AIGenerationError(message="Gemini embedding failed.", details={"error": str(exc)}) from exc
        return vectors

    @_retry_on_transient_errors()
    async def complete(self, prompt: str, system_prompt: str = "", max_output_tokens: int = 400, temperature: float = 0.2) -> str:
        """One-shot text generation (summaries, internal tasks)."""
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt or None,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                ),
            )
        except Exception as exc:
            logger.exception("Gemini API call failed.")
            raise AIGenerationError(message="Gemini API call failed.", details={"error": str(exc)}) from exc
        text = getattr(response, "text", None)
        if not text:
            raise AIGenerationError(message="Gemini returned an empty response.")
        return text.strip()
