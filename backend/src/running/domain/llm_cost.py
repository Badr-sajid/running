"""What an LLM call costs, from its token counts (NFR4, AD-7)."""

from dataclasses import dataclass

# US dollars per million tokens: input, output, cache read, cache write (5 min).
PRICES_USD: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-opus-4-8": (5.00, 25.00, 0.50, 6.25),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
}


@dataclass(frozen=True)
class Usage:
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


def cost_usd(usage: Usage) -> float:
    # The server-side fallback may answer with a model not listed here: the call is
    # paid, so it is counted at the highest price rather than lost (NFR4).
    price_in, price_out, price_read, price_write = PRICES_USD.get(
        usage.model, max(PRICES_USD.values())
    )
    return (
        usage.input_tokens * price_in
        + usage.output_tokens * price_out
        + usage.cache_read_tokens * price_read
        + usage.cache_write_tokens * price_write
    ) / 1_000_000


def cost_eur(usage: Usage, eur_per_usd: float) -> float:
    return cost_usd(usage) * eur_per_usd
