"""The Llm port on the Claude API (AD-7).

Adaptive thinking (Claude Opus 5.5 cannot run without it), an explicit effort, a JSON
schema for the reply, and the server-side fallback on a policy refusal. The SDK
retries transient errors itself. Prompts are never logged (NFR4).
"""

import time

import anthropic
import httpx2

from running.application.ports.llm import LlmReply, LlmRequest, LlmUnavailable

FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_TOKENS = 64000


class AnthropicLlm:
    def __init__(self, api_key: str | None = None) -> None:
        # None: the SDK reads ANTHROPIC_API_KEY from the environment.
        self._client = anthropic.Anthropic(api_key=api_key)

    def complete(self, request: LlmRequest) -> LlmReply:
        start = time.monotonic()
        try:
            with self._client.with_options(
                timeout=request.timeout_s
            ).beta.messages.stream(
                model=request.model,
                max_tokens=MAX_TOKENS,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                thinking={"type": "adaptive"},
                output_config={
                    "effort": request.effort,
                    "format": {"type": "json_schema", "schema": request.schema},
                },
                system=request.system,
                messages=[{"role": "user", "content": request.prompt}],
            ) as stream:
                # The SDK timeout bounds each read, not the whole answer: the
                # cycle's deadline is checked on every event (AD-7, NFR9).
                deadline = start + request.timeout_s
                for _ in stream:
                    if time.monotonic() > deadline:
                        raise LlmUnavailable("LLM_TIMEOUT", "délai dépassé")
                message = stream.get_final_message()
        except anthropic.APITimeoutError as error:
            raise LlmUnavailable("LLM_TIMEOUT", "délai dépassé") from error
        except anthropic.RateLimitError as error:
            raise LlmUnavailable("LLM_QUOTA", "quota atteint") from error
        except anthropic.AuthenticationError as error:
            raise LlmUnavailable("LLM_AUTH", "clé refusée") from error
        except anthropic.APIStatusError as error:
            raise LlmUnavailable(
                "LLM_ERROR", f"erreur {error.status_code} de l'API"
            ) from error
        except anthropic.APIConnectionError as error:
            raise LlmUnavailable("LLM_UNREACHABLE", "API injoignable") from error
        except anthropic.APIError as error:
            raise LlmUnavailable("LLM_ERROR", "erreur de l'API") from error
        # Once the answer streams, the SDK lets the errors of httpx2 through.
        except httpx2.TimeoutException as error:
            raise LlmUnavailable("LLM_TIMEOUT", "délai dépassé") from error
        except httpx2.HTTPError as error:
            raise LlmUnavailable("LLM_UNREACHABLE", "connexion coupée") from error
        usage = message.usage
        text = None
        if message.stop_reason not in ("refusal", "max_tokens"):
            text = next((b.text for b in message.content if b.type == "text"), None)
        return LlmReply(
            text=text,
            model=message.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.cache_read_input_tokens or 0,
            cache_write_tokens=usage.cache_creation_input_tokens or 0,
            duration_s=time.monotonic() - start,
        )
