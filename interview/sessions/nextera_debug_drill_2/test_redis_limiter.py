"""
Tests for RedisLimiter — skip if Redis isn't running.

  docker run --rm -p 6379:6379 redis:7
  pip install redis
  python -m pytest test_redis_limiter.py -v --rootdir=.
"""

from __future__ import annotations

import uuid

import pytest

redis = pytest.importorskip("redis")

from redis_limiter import RedisLimiter


def _redis_or_skip():
    try:
        r = redis.Redis(host="localhost", port=6379, decode_responses=True)
        r.ping()
        return r
    except redis.ConnectionError:
        pytest.skip("Redis not available on localhost:6379")


@pytest.fixture
def lim():
    r = _redis_or_skip()
    prefix = f"test-ratelimit-{uuid.uuid4().hex[:8]}"
    limiter = RedisLimiter(max_events=2, window=10.0, r=r, key_prefix=prefix)
    yield limiter
    # cleanup keys for this prefix
    for key in r.scan_iter(match=f"{prefix}:*"):
        r.delete(key)


def test_sliding_window_lua(lim):
    assert lim.allow("S1", 0.0) is True
    assert lim.allow("S1", 5.0) is True
    assert lim.allow("S1", 6.0) is False
    assert lim.allow("S1", 10.1) is True
    assert lim.allow("S2", 6.0) is True


def test_pipeline_variant(lim):
    assert lim.allow_pipeline_non_atomic("A", 1.0) is True
    assert lim.allow_pipeline_non_atomic("A", 2.0) is True
    assert lim.allow_pipeline_non_atomic("A", 2.5) is False


def test_empty_site_id(lim):
    with pytest.raises(ValueError):
        lim.allow("", 1.0)
    with pytest.raises(ValueError):
        lim.allow("   ", 1.0)
