"""
Unified LLM client — works with ANY OpenAI-compatible provider
plus Anthropic native SDK.

Set in .env:
  API_PROVIDER = anthropic | openai | kimi | gemini | groq | ollama | custom
  API_KEY      = your key
  BASE_URL     = provider endpoint (leave blank for Anthropic default)
  MODEL        = model name
"""
from __future__ import annotations
from abc import ABC, abstractmethod


class BaseLLMClient(ABC):
    @abstractmethod
    def chat(self, system: str, user: str, max_tokens: int) -> str:
        ...


class AnthropicClient(BaseLLMClient):
    """Anthropic native SDK — supports prompt caching."""

    def __init__(self, api_key: str, base_url: str | None, model: str):
        import anthropic
        kwargs: dict = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = anthropic.Anthropic(**kwargs)
        self._model = model

    def chat(self, system: str, user: str, max_tokens: int) -> str:
        resp = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=[{
                "type": "text",
                "text": system,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{"role": "user", "content": user}],
        )
        return resp.content[0].text


class OpenAICompatClient(BaseLLMClient):
    """
    OpenAI-compatible client — works with:
      OpenAI, Kimi (Moonshot), Gemini (compat), Groq,
      Ollama, LM Studio, Together, DeepSeek, Mistral, Azure, …
    """

    def __init__(self, api_key: str, base_url: str, model: str):
        from openai import OpenAI
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def chat(self, system: str, user: str, max_tokens: int) -> str:
        resp = self._client.chat.completions.create(
            model=self._model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": user},
            ],
        )
        return resp.choices[0].message.content or ""


# ── Factory ────────────────────────────────────────────────────────────────────

_singleton: BaseLLMClient | None = None


def get_client() -> BaseLLMClient:
    global _singleton
    if _singleton is not None:
        return _singleton

    import config

    provider = (config.API_PROVIDER or "anthropic").lower().strip()

    if provider == "anthropic":
        _singleton = AnthropicClient(
            api_key=config.API_KEY,
            base_url=config.BASE_URL or None,
            model=config.MODEL,
        )
    else:
        if not config.BASE_URL:
            raise ValueError(
                f"BASE_URL must be set for provider '{provider}'. "
                "See .env.example for reference URLs."
            )
        _singleton = OpenAICompatClient(
            api_key=config.API_KEY,
            base_url=config.BASE_URL,
            model=config.MODEL,
        )

    return _singleton


def reset_client() -> None:
    """Call after changing config at runtime."""
    global _singleton
    _singleton = None
