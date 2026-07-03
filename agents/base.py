import asyncio
import json
from google import genai
from google.genai import types


class BaseAgent:
    """Shared base for all specialized agents — provides async LLM access."""

    def __init__(self, client: genai.Client):
        self.client = client

    # ── Synchronous LLM call (runs in thread-pool via run_in_executor) ──
    def _call_llm_sync(
        self,
        system_instruction: str,
        user_message: str,
        temperature: float = 0.7,
    ) -> str:
        if not self.client:
            return "__NO_CLIENT__"
        try:
            response = self.client.models.generate_content(
                model="gemini-2.0-flash",
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                ),
            )
            return response.text.strip()
        except Exception as exc:
            print(f"[{self.__class__.__name__}] LLM error: {exc}")
            if "RESOURCE_EXHAUSTED" in str(exc) or "429" in str(exc):
                return "__RATE_LIMITED__"
            return "__LLM_ERROR__"

    # ── Async wrapper — awaitable in coroutines ──────────────────────
    async def call_llm(
        self,
        system_instruction: str,
        user_message: str,
        temperature: float = 0.7,
    ) -> str:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._call_llm_sync, system_instruction, user_message, temperature
        )

    # ── Retry wrapper — retries once on empty/error responses ────────
    async def call_llm_with_retry(
        self,
        system_instruction: str,
        user_message: str,
        temperature: float = 0.7,
        max_retries: int = 1,
    ) -> str:
        """Call LLM with automatic retry on failure; returns '' on total failure."""
        for attempt in range(max_retries + 1):
            result = await self.call_llm(system_instruction, user_message, temperature)
            if result and result not in ("__RATE_LIMITED__", "__LLM_ERROR__", "__NO_CLIENT__"):
                return result
            if attempt < max_retries:
                # Brief back-off before retry
                await asyncio.sleep(1.5)
                print(f"[{self.__class__.__name__}] Retrying (attempt {attempt + 2})…")
        return ""

    # ── JSON helper ──────────────────────────────────────────────────
    @staticmethod
    def parse_json_safe(text: str) -> dict:
        """Strip markdown code fences and parse JSON safely."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            inner = lines[1:] if len(lines) > 1 else lines
            text = "\n".join(ln for ln in inner if ln.strip() != "```")
        try:
            return json.loads(text)
        except Exception:
            return {}
