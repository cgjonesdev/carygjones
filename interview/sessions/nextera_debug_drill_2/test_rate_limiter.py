"""Failing tests for debug drill 2."""

from rate_limiter import RateLimiter


def test_rate_limiter_sliding_window():
    lim = RateLimiter(max_events=2, window_seconds=10.0)

    assert lim.allow("S1", 0.0) is True
    assert lim.allow("S1", 5.0) is True
    assert lim.allow("S1", 6.0) is False  # already at max inside window
    assert lim.allow("S1", 10.1) is True  # 0.0 aged out; room again
    assert lim.allow("S2", 6.0) is True  # other site unaffected


def test_rate_limiter_independent_sites():
    lim = RateLimiter(max_events=1, window_seconds=60.0)
    assert lim.allow("A", 1.0) is True
    assert lim.allow("B", 1.0) is True
    assert lim.allow("A", 2.0) is False
