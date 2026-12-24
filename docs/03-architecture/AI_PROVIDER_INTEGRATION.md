# CreatorMitra — AI Provider Integration & Fallback Design

**Implemented In:** [provider.py](../../backend/app/modules/ai_engine/provider.py)  
**Configuration:** [config.py](../../backend/app/core/config.py), [logging.py](../../backend/app/core/logging.py)

## 1. Provider-Independent Contract

CreatorMitra separates business/scoring rules from LLM narration behind `AIProviderProtocol`:

- **`DeterministicAIProvider`** (`provider_name="deterministic"`): Default local/CI provider when no external AI key is configured. Triggers honest `deterministic_fallback` immediately with zero network calls.
- **`GeminiAIProvider`** (`provider_name="gemini"`): Uses Google Generative Language REST API (`/v1beta/models/{model}:generateContent`) over `httpx.AsyncClient` with `responseMimeType: "application/json"`, bounded `maxOutputTokens`, and header-only API key delivery (`x-goog-api-key`, never query-string keys).
- **`OpenAIAIProvider`** (`provider_name="openai"`): Uses OpenAI Chat Completions JSON-object mode (`/v1/chat/completions`) with Bearer token auth and bounded `max_tokens`.

No external AI SDK dependency bloat is required; existing `httpx` manages timeouts and HTTP transport consistently.

## 2. Environment Configuration

| Environment Variable | Default | Production / Staging Guard |
| --- | --- | --- |
| `AI_PROVIDER` | `deterministic` | `deterministic`, `gemini`, or `openai` |
| `AI_MODEL` | `gemini-2.5-flash` | Non-empty string |
| `AI_GEMINI_API_KEY` | `None` | Required & rejected if weak/placeholder when `AI_PROVIDER=gemini` |
| `AI_OPENAI_API_KEY` | `None` | Required & rejected if weak/placeholder when `AI_PROVIDER=openai` |
| `AI_TIMEOUT_SECONDS` | `20.0` | Clamped `[1.0, 120.0]` |
| `AI_MAX_RETRIES` | `2` | Clamped `[0, 5]` |
| `AI_MAX_OUTPUT_TOKENS` | `1800` | Clamped `[256, 8192]` |
| `AI_ENABLE_FALLBACK` | `true` | Enables fail-safe deterministic fallback on transient LLM errors |

## 3. Structured Output Validation & Retry Loop

`generate_validated_json()` enforces fail-closed structured JSON parsing:

1. Invoke `provider.generate_json(...)` within `ai_timeout_seconds` and `ai_max_output_tokens`.
2. Strip optional markdown JSON fences (` ```json ... ``` `).
3. Parse strict JSON via `json.loads()` and validate against strict Pydantic v2 models (`extra="forbid"`):
   - `AIStrategyRefinementSchema`
   - `AIContentIdeasBatchSchema`
4. On `AIProviderError`, `json.JSONDecodeError`, or `ValidationError`, retry up to `ai_max_retries` times with bounded backoff (`min(0.2 * attempt, 1.0)` seconds).
5. If all attempts fail and `ai_enable_fallback=True`, return `StructuredGenerationOutcome(payload=None, generation_mode="deterministic_fallback", provider="deterministic", fallback_reason=...)`.

## 4. Security & Secret Hygiene

- `SENSITIVE_KEYS` in [logging.py](../../backend/app/core/logging.py) scrubs `ai_gemini_api_key`, `ai_openai_api_key`, `gemini_api_key`, `openai_api_key`, and `x-goog-api-key` to `[REDACTED]`.
- Error messages wrapped in `AIProviderError` expose only sanitized HTTP status or exception class names — never headers, request payloads, or keys.
- Untrusted user-supplied captions/bios/goals are sanitized with `sanitize_untrusted_text()` and placed strictly in structured JSON context fields wrapped by system instructions warning against prompt injection.
