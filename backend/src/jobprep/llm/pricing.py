"""Cost estimates per call. Prices in USD per 1M tokens.

These are ESTIMATES for showing users their spend. Verify against the live pricing
page when changing models: https://platform.claude.com/docs/en/about-claude/pricing
"""

from __future__ import annotations

from dataclasses import dataclass

from jobprep.llm.types import Usage


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_read: float
    cache_write: float  # 5-minute cache writes cost 1.25x input


def _p(inp: float, out: float, cache_read: float) -> Price:
    return Price(inp, out, cache_read, inp * 1.25)


PRICES: dict[str, Price] = {
    "claude-opus-5-5": _p(4.00, 20.00, 0.20),
    "claude-sonnet-5-5": _p(2.00, 10.00, 0.10),
    "claude-haiku-5-5": _p(0.10, 0.50, 0.01),
}

# Web search is billed per search on top of tokens. Placeholder until verified.
WEB_SEARCH_USD = 0.01


def estimate_cost(model: str, usage: Usage) -> float:
    price = PRICES.get(model)
    if price is None:
        return 0.0
    cost = (
        usage.input_tokens * price.input
        + usage.output_tokens * price.output
        + usage.cache_read_tokens * price.cache_read
        + usage.cache_write_tokens * price.cache_write
    ) / 1_000_000
    return round(cost + usage.web_searches * WEB_SEARCH_USD, 6)
