"""The LLM, behind a port (AD-7): Anthropic in v1, a recorded fake in the tests."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class LlmRequest:
    usage: str  # plan, feedback, ai_edit (AD-7)
    model: str
    effort: str  # always explicit (AD-7)
    system: str
    prompt: str
    schema: dict[str, Any]  # JSON schema the reply must follow
    timeout_s: float


@dataclass(frozen=True)
class LlmReply:
    text: str | None  # None when the model refused
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    duration_s: float

    @property
    def refused(self) -> bool:
        return self.text is None


class LlmUnavailable(Exception):
    """No reply: network, quota, time-out or server error."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class Llm(Protocol):
    def complete(self, request: LlmRequest) -> LlmReply: ...
