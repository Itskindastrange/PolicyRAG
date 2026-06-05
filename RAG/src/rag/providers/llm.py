"""LLM provider implementations (all deterministic, temperature=0).

* :class:`GeminiLLM` — default cloud backend (google-genai).
* :class:`OpenAILLM`, :class:`AnthropicLLM` — optional cloud backends.
* :class:`OllamaLLM` — local, key-free (HTTP to a running ollama server).

SDK clients are built lazily; a missing key or SDK raises :class:`BackendError`
with an actionable hint.
"""

from __future__ import annotations

from ..config import Settings
from ..errors import BackendError
from .base import LLMProvider, call_with_retry

_TEMPERATURE = 0.0


class GeminiLLM(LLMProvider):
    def __init__(self, settings: Settings):
        self._model = settings.llm_model
        self._api_key = settings.google_api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise BackendError("Gemini LLM needs GOOGLE_API_KEY. Set it in .env or the environment.")
            try:
                from google import genai
            except ImportError as exc:  # pragma: no cover
                raise BackendError("Install google-genai to use the Gemini backend.") from exc
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def generate(self, system: str, user: str) -> str:
        from google.genai import types

        client = self._get_client()
        try:
            resp = call_with_retry(lambda: client.models.generate_content(
                model=self._model,
                contents=user,
                config=types.GenerateContentConfig(
                    temperature=_TEMPERATURE,
                    system_instruction=system,
                ),
            ))
        except Exception as exc:
            raise BackendError(f"Gemini generation failed: {exc}") from exc
        return (resp.text or "").strip()

    @property
    def model_id(self) -> str:
        return self._model


class OpenAILLM(LLMProvider):
    def __init__(self, settings: Settings):
        self._model = settings.llm_model
        self._api_key = settings.openai_api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise BackendError("OpenAI LLM needs OPENAI_API_KEY. Set it in .env or the environment.")
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise BackendError("Install openai to use the OpenAI backend (`pip install openai`).") from exc
            self._client = OpenAI(api_key=self._api_key)
        return self._client

    def generate(self, system: str, user: str) -> str:
        client = self._get_client()
        try:
            resp = client.chat.completions.create(
                model=self._model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=_TEMPERATURE,
            )
        except Exception as exc:
            raise BackendError(f"OpenAI generation failed: {exc}") from exc
        return (resp.choices[0].message.content or "").strip()

    @property
    def model_id(self) -> str:
        return self._model


class AnthropicLLM(LLMProvider):
    def __init__(self, settings: Settings):
        self._model = settings.llm_model
        self._api_key = settings.anthropic_api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise BackendError("Anthropic LLM needs ANTHROPIC_API_KEY. Set it in .env or the environment.")
            try:
                import anthropic
            except ImportError as exc:
                raise BackendError("Install anthropic to use the Anthropic backend (`pip install anthropic`).") from exc
            self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    def generate(self, system: str, user: str) -> str:
        client = self._get_client()
        try:
            resp = client.messages.create(
                model=self._model,
                system=system,
                messages=[{"role": "user", "content": user}],
                temperature=_TEMPERATURE,
                max_tokens=1024,
            )
        except Exception as exc:
            raise BackendError(f"Anthropic generation failed: {exc}") from exc
        return "".join(block.text for block in resp.content if getattr(block, "type", None) == "text").strip()

    @property
    def model_id(self) -> str:
        return self._model


class OllamaLLM(LLMProvider):
    def __init__(self, settings: Settings):
        self._model = settings.llm_model
        self._host = settings.ollama_host.rstrip("/")

    def generate(self, system: str, user: str) -> str:
        try:
            import requests
        except ImportError as exc:  # pragma: no cover
            raise BackendError("Install requests to use the Ollama backend.") from exc
        url = f"{self._host}/api/chat"
        payload = {
            "model": self._model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "options": {"temperature": _TEMPERATURE},
        }
        try:
            resp = requests.post(url, json=payload, timeout=120)
            resp.raise_for_status()
        except Exception as exc:
            raise BackendError(
                f"Ollama request to {url} failed: {exc}. Is `ollama serve` running and the model pulled?"
            ) from exc
        return (resp.json().get("message", {}).get("content") or "").strip()

    @property
    def model_id(self) -> str:
        return self._model


class GroqLLM(LLMProvider):
    def __init__(self, settings: Settings):
        self._model = settings.llm_model
        self._api_key = settings.groq_api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise BackendError("Groq LLM needs GROQ_API_KEY. Set it in .env or the environment.")
            try:
                from groq import Groq
            except ImportError as exc:
                raise BackendError("Install groq to use the Groq backend (`pip install groq`).") from exc
            self._client = Groq(api_key=self._api_key)
        return self._client

    def generate(self, system: str, user: str) -> str:
        client = self._get_client()
        try:
            resp = client.chat.completions.create(
                model=self._model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=_TEMPERATURE,
            )
        except Exception as exc:
            raise BackendError(f"Groq generation failed: {exc}") from exc
        return (resp.choices[0].message.content or "").strip()

    @property
    def model_id(self) -> str:
        return self._model
