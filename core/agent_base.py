from __future__ import annotations
import json
import re
import time
from abc import ABC, abstractmethod
from rich.console import Console
from . import memory as mem
from .llm_client import get_client
import config

console = Console()


def _classify_error(e: Exception) -> str:
    """
    Classify any provider error without importing provider-specific SDKs.
    Works for Anthropic, OpenAI, Kimi, Gemini, Groq, Ollama, etc.
    """
    cls  = type(e).__name__.lower()
    msg  = str(e).lower()

    if "ratelimit" in cls or "rate_limit" in cls or "429" in msg or "rate limit" in msg:
        return "rate_limit"
    if any(c in msg for c in ["500", "502", "503", "504"]) or "servererror" in cls:
        return "server_error"
    if "timeout" in cls or "timeout" in msg:
        return "timeout"
    if "connection" in cls or "connection" in msg:
        return "connection"
    return "other"


class AgentBase(ABC):
    name:  str = ""
    role:  str = ""
    goal:  str = ""
    emoji: str = "[?]"

    def __init__(self, session_id: str):
        self.session_id = session_id

    def _log(self, msg: str) -> None:
        console.print(f"  {self.emoji} [bold]{self.name}[/bold]: {msg}")

    # ── LLM call with provider-agnostic retry ─────────────────────────────────

    def _call_llm(
        self,
        system_prompt: str,
        user_message: str,
        max_tokens: int = config.MAX_TOKENS,
    ) -> str:
        mem.save(self.session_id, self.name, "user", user_message[:500])
        client = get_client()
        last_err: Exception | None = None

        for attempt in range(1, config.HARD_MAX_API + 1):
            try:
                result = client.chat(system_prompt, user_message, max_tokens)
                mem.save(self.session_id, self.name, "assistant", result[:500])
                return result

            except Exception as e:
                kind = _classify_error(e)
                last_err = e

                if kind == "rate_limit":
                    wait = min(2 ** attempt * 10, 120)
                    self._log(f"Rate limited — waiting {wait}s (attempt {attempt}/{config.HARD_MAX_API})")
                    time.sleep(wait)

                elif kind in ("server_error", "timeout", "connection"):
                    wait = 2 ** attempt * 3
                    self._log(f"{kind} — retrying in {wait}s (attempt {attempt}/{config.HARD_MAX_API})")
                    time.sleep(wait)

                else:
                    # Non-retryable (auth error, bad request, etc.)
                    raise

        raise RuntimeError(
            f"{self.name}: API failed after {config.HARD_MAX_API} attempts. "
            f"Last error ({type(last_err).__name__}): {last_err}"
        )

    # ── JSON extraction with self-healing ─────────────────────────────────────

    def _extract_json(self, text: str) -> dict | list:
        # Strategy 1: ```json ... ``` block
        m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if m:
            try:
                return json.loads(m.group(1).strip())
            except json.JSONDecodeError:
                pass

        # Strategy 2: raw strip
        try:
            return json.loads(text.strip())
        except json.JSONDecodeError:
            pass

        # Strategy 3: find outermost { } or [ ]
        for s, e in [('{', '}'), ('[', ']')]:
            si, ei = text.find(s), text.rfind(e)
            if si != -1 and ei > si:
                try:
                    return json.loads(text[si:ei + 1])
                except json.JSONDecodeError:
                    pass

        raise json.JSONDecodeError("No valid JSON found in response", text, 0)

    def _call_and_parse(
        self,
        system_prompt: str,
        user_message: str,
        max_tokens: int = config.MAX_TOKENS,
    ) -> dict | list:
        """
        Call LLM and parse JSON.
        If parsing fails, automatically asks the LLM to fix its own output
        (up to HARD_MAX_JSON attempts) before giving up.
        """
        raw = self._call_llm(system_prompt, user_message, max_tokens)
        last_raw = raw
        last_err = ""

        for attempt in range(1, config.HARD_MAX_JSON + 1):
            try:
                return self._extract_json(last_raw)

            except (json.JSONDecodeError, ValueError) as ex:
                last_err = str(ex)
                if attempt >= config.HARD_MAX_JSON:
                    break

                self._log(f"JSON parse failed (attempt {attempt}/{config.HARD_MAX_JSON}) — self-healing...")
                last_raw = self._call_llm(
                    "You are a JSON repair specialist. "
                    "The previous LLM response contained malformed JSON. "
                    "Return ONLY valid JSON — no explanation, no markdown fences, no prose. "
                    "Raw JSON only, starting with {{ or [.",
                    f"JSON parse error: {last_err}\n\n"
                    f"Malformed response:\n{last_raw}\n\n"
                    "Return the corrected valid JSON now.",
                    max_tokens=max_tokens,
                )

        raise ValueError(
            f"{self.name}: JSON self-healing failed after {config.HARD_MAX_JSON} attempts. "
            f"Last error: {last_err}. "
            f"Last raw (first 400 chars): {last_raw[:400]}"
        )

    @abstractmethod
    def run(self, *args, **kwargs):
        pass
