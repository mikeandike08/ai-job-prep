from jobprep.llm.pricing import estimate_cost
from jobprep.llm.types import Usage


def test_opus_cost():
    u = Usage(input_tokens=1_000_000, output_tokens=1_000_000)
    assert estimate_cost("claude-opus-5-5", u) == 24.0


def test_cache_reads_are_cheap():
    cached = estimate_cost("claude-opus-5-5", Usage(cache_read_tokens=1_000_000))
    fresh = estimate_cost("claude-opus-5-5", Usage(input_tokens=1_000_000))
    assert cached < fresh / 10


def test_unknown_model_is_free():
    assert estimate_cost("some-local-model", Usage(input_tokens=10**6)) == 0.0
