"""Provider-independent structured JSON AI interface with bounded retries & safe fallback."""

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

TModel = TypeVar("TModel", bound=BaseModel)
ProviderName = Literal["deterministic", "gemini", "openai"]


class AIProviderError(Exception):
    """Sanitized AI provider invocation or output-validation error (never contains secrets)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class AIProviderRawResult:
    """Raw structured payload returned by an AI provider before schema validation."""

    provider: ProviderName
    model_name: str
    content: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class StructuredGenerationOutcome[TModel: BaseModel]:
    """Validated generation outcome explicitly tracking AI vs deterministic fallback provenance."""

    payload: TModel | None
    generation_mode: Literal["ai_generated", "deterministic_fallback"]
    provider: ProviderName
    model_name: str | None
    fallback_reason: str | None


class AIProviderProtocol(Protocol):
    """Provider-independent contract for structured JSON generation."""

    @property
    def provider_name(self) -> ProviderName:
        """Canonical provider identifier."""

    @property
    def model_name(self) -> str:
        """Configured model name."""

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> AIProviderRawResult:
        """Generate a raw JSON string within configured timeout and output token bounds."""


def _extract_json_text(raw_text: str) -> str:
    """Strip optional markdown JSON fences cleanly before strict JSON decoding."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


class DeterministicAIProvider:
    """Explicit no-LLM placeholder signalling deterministic fallback execution."""

    provider_name: ProviderName = "deterministic"

    def __init__(self, model_name: str = "deterministic-rules-v1") -> None:
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> AIProviderRawResult:
        raise AIProviderError(
            "AI_PROVIDER_UNCONFIGURED",
            "No external LLM provider configured; using deterministic fallback engine.",
        )


class GeminiAIProvider:
    """Google Gemini API provider using JSON response MIME mode and header-only API key auth."""

    provider_name: ProviderName = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        timeout_seconds: float = 20.0,
        http_client: httpx.AsyncClient | None = None,
        base_url: str = "https://generativelanguage.googleapis.com",
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._http_client = http_client
        self._base_url = base_url.rstrip("/")

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> AIProviderRawResult:
        url = f"{self._base_url}/v1beta/models/{self._model_name}:generateContent"
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": max_output_tokens,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        close_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=self._timeout_seconds)
        try:
            resp = await client.post(url, json=body, headers=headers, timeout=self._timeout_seconds)
        except httpx.TimeoutException as exc:
            raise AIProviderError("AI_PROVIDER_TIMEOUT", "Gemini request timed out.") from exc
        except httpx.HTTPError as exc:
            raise AIProviderError("AI_PROVIDER_HTTP_ERROR", "Gemini HTTP transport error.") from exc
        finally:
            if close_client:
                await client.aclose()

        if resp.status_code >= 400:
            raise AIProviderError(
                "AI_PROVIDER_REJECTED",
                f"Gemini returned HTTP status {resp.status_code}.",
            )
        try:
            data = resp.json()
            candidates = data["candidates"]
            text_out = candidates[0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            return AIProviderRawResult(
                provider="gemini",
                model_name=self._model_name,
                content=str(text_out),
                input_tokens=int(usage.get("promptTokenCount", 0) or 0),
                output_tokens=int(usage.get("candidatesTokenCount", 0) or 0),
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "AI_PROVIDER_BAD_RESPONSE",
                "Gemini response structure was missing expected text candidate.",
            ) from exc


class OpenAIAIProvider:
    """OpenAI-compatible Chat Completions JSON-object provider."""

    provider_name: ProviderName = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gpt-4o-mini",
        timeout_seconds: float = 20.0,
        http_client: httpx.AsyncClient | None = None,
        base_url: str = "https://api.openai.com",
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._http_client = http_client
        self._base_url = base_url.rstrip("/")

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> AIProviderRawResult:
        url = f"{self._base_url}/v1/chat/completions"
        body: dict[str, Any] = {
            "model": self._model_name,
            "temperature": 0.3,
            "max_tokens": max_output_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        close_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=self._timeout_seconds)
        try:
            resp = await client.post(url, json=body, headers=headers, timeout=self._timeout_seconds)
        except httpx.TimeoutException as exc:
            raise AIProviderError("AI_PROVIDER_TIMEOUT", "OpenAI request timed out.") from exc
        except httpx.HTTPError as exc:
            raise AIProviderError("AI_PROVIDER_HTTP_ERROR", "OpenAI HTTP transport error.") from exc
        finally:
            if close_client:
                await client.aclose()

        if resp.status_code >= 400:
            raise AIProviderError(
                "AI_PROVIDER_REJECTED",
                f"OpenAI returned HTTP status {resp.status_code}.",
            )
        try:
            data = resp.json()
            text_out = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return AIProviderRawResult(
                provider="openai",
                model_name=self._model_name,
                content=str(text_out),
                input_tokens=int(usage.get("prompt_tokens", 0) or 0),
                output_tokens=int(usage.get("completion_tokens", 0) or 0),
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "AI_PROVIDER_BAD_RESPONSE",
                "OpenAI response structure was missing expected message content.",
            ) from exc


def build_ai_provider(
    settings: Settings | None = None,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> AIProviderProtocol:
    """Resolve active AI provider cleanly; fail closed to DeterministicAIProvider without keys."""
    cfg = settings or get_settings()
    if cfg.ai_provider == "gemini" and cfg.ai_gemini_api_key:
        return GeminiAIProvider(
            api_key=cfg.ai_gemini_api_key,
            model_name=cfg.ai_model,
            timeout_seconds=cfg.ai_timeout_seconds,
            http_client=http_client,
        )
    if cfg.ai_provider == "openai" and cfg.ai_openai_api_key:
        model = cfg.ai_model if "gpt" in cfg.ai_model.lower() else "gpt-4o-mini"
        return OpenAIAIProvider(
            api_key=cfg.ai_openai_api_key,
            model_name=model,
            timeout_seconds=cfg.ai_timeout_seconds,
            http_client=http_client,
        )
    return DeterministicAIProvider()


async def generate_validated_json[TModel: BaseModel](
    provider: AIProviderProtocol,
    *,
    schema_cls: type[TModel],
    system_prompt: str,
    user_prompt: str,
    settings: Settings | None = None,
) -> StructuredGenerationOutcome[TModel]:
    """Execute bounded retries & strict schema validation with honest deterministic fallback."""
    cfg = settings or get_settings()
    if provider.provider_name == "deterministic":
        return StructuredGenerationOutcome(
            payload=None,
            generation_mode="deterministic_fallback",
            provider="deterministic",
            model_name=provider.model_name,
            fallback_reason=(
                "No external AI provider credentials configured; "
                "using deterministic rule engine."
            ),
        )

    last_error = "Unknown AI provider failure."
    max_attempts = cfg.ai_max_retries + 1
    for attempt in range(1, max_attempts + 1):
        try:
            raw = await provider.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                max_output_tokens=cfg.ai_max_output_tokens,
            )
            cleaned_json = _extract_json_text(raw.content)
            parsed = json.loads(cleaned_json)
            validated = schema_cls.model_validate(parsed)
            return StructuredGenerationOutcome(
                payload=validated,
                generation_mode="ai_generated",
                provider=raw.provider,
                model_name=raw.model_name,
                fallback_reason=None,
            )
        except (AIProviderError, ValueError, json.JSONDecodeError, ValidationError) as exc:
            last_error = exc.message if isinstance(exc, AIProviderError) else type(exc).__name__
            logger.warning(
                "ai_provider_attempt_failed",
                provider=provider.provider_name,
                attempt=attempt,
                max_attempts=max_attempts,
                error=last_error,
            )
            if attempt < max_attempts:
                await asyncio.sleep(min(0.2 * attempt, 1.0))

    if not cfg.ai_enable_fallback:
        raise AIProviderError("AI_GENERATION_FAILED", last_error)

    return StructuredGenerationOutcome(
        payload=None,
        generation_mode="deterministic_fallback",
        provider="deterministic",
        model_name="deterministic-rules-v1",
        fallback_reason=f"Provider fallback triggered ({provider.provider_name}: {last_error}).",
    )
