"""The LLM adapter: every failure has its code, and every paid call its cost."""

from types import SimpleNamespace

import httpx2
import pytest

from running.adapters.llm.anthropic_llm import AnthropicLlm
from running.application.ports.llm import LlmRequest, LlmUnavailable
from running.domain.llm_cost import PRICES_USD, Usage, cost_usd


class Cut:
    """A stream whose connection fails once the answer has started."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __iter__(self):
        yield object()
        raise self.error


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (httpx2.ReadTimeout("slow"), "LLM_TIMEOUT"),
        (httpx2.RemoteProtocolError("closed"), "LLM_UNREACHABLE"),
    ],
)
def test_a_connection_cut_during_the_answer_has_its_code(error, code) -> None:
    llm = AnthropicLlm(api_key="test")
    messages = SimpleNamespace(stream=lambda **_: Cut(error))
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    llm._client = SimpleNamespace(with_options=lambda **_: client)
    request = LlmRequest(
        usage="ai_edit",
        model="m",
        effort="low",
        system="",
        prompt="",
        schema={},
        timeout_s=60,
    )
    with pytest.raises(LlmUnavailable) as failed:
        llm.complete(request)
    assert failed.value.code == code


def test_a_model_without_a_price_counts_at_the_highest_one() -> None:
    dearest = max(PRICES_USD, key=lambda m: PRICES_USD[m])
    usage = Usage(dearest, 1000, 1000)
    assert cost_usd(Usage("a-model-to-come", 1000, 1000)) == cost_usd(usage) > 0
