"""
Redis-backed sliding-window rate limiter (NextEra prep).

Same allow(site_id, timestamp) contract as the in-memory Limiter.
Uses a sorted set per site; prune with ZREMRANGEBYSCORE.

Atomic path: Lua script runs prune → count → optional ZADD as one unit
so two app servers can't both slip past the capacity check.

Requires: pip install redis
Optional local Redis: docker run -p 6379:6379 redis:7
"""

from __future__ import annotations

from typing import Optional

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None  # type: ignore


# prune → zcard → maybe zadd + expire (atomic)
_ALLOW_LUA = """
local key = KEYS[1]
local cutoff = tonumber(ARGV[1])
local max_events = tonumber(ARGV[2])
local ts = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])

redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)
local count = redis.call('ZCARD', key)
if count >= max_events then
  return 0
end
redis.call('ZADD', key, ts, tostring(ts))
redis.call('EXPIRE', key, ttl)
return 1
"""


class RedisLimiter:
    """
    Shared sliding-window limiter for multi-instance deploys.

    Redis key:  ratelimit:{site_id}
    Sorted set: score = timestamp, member = str(timestamp)
    """

    def __init__(
        self,
        max_events: int,
        window: float,
        r: Optional["redis.Redis"] = None,
        key_prefix: str = "ratelimit",
    ) -> None:
        if redis is None:
            raise ImportError("Install redis: pip install redis")
        if max_events < 1:
            raise ValueError("max_events must be >= 1")
        if window <= 0:
            raise ValueError("window must be > 0")

        self.max_events = max_events
        self.window = window
        self.key_prefix = key_prefix
        self.r = r or redis.Redis(host="localhost", port=6379, decode_responses=True)
        self._allow_script = self.r.register_script(_ALLOW_LUA)

    def _key(self, site_id: str) -> str:
        return f"{self.key_prefix}:{site_id}"

    def allow(self, site_id: str, timestamp: float) -> bool:
        site_id = (site_id or "").strip()
        if not site_id:
            raise ValueError("site_id must be a valid string value")

        cutoff = timestamp - self.window
        ttl = max(int(self.window) + 1, 1)
        ok = self._allow_script(
            keys=[self._key(site_id)],
            args=[cutoff, self.max_events, timestamp, ttl],
        )
        return bool(ok)

    def allow_pipeline_non_atomic(self, site_id: str, timestamp: float) -> bool:
        """
        Same logic with a pipeline (clearer to read; small race under load).
        Prefer allow() / Lua in production.
        """
        site_id = (site_id or "").strip()
        if not site_id:
            raise ValueError("site_id must be a valid string value")

        key = self._key(site_id)
        cutoff = timestamp - self.window

        pipe = self.r.pipeline()
        pipe.zremrangebyscore(key, "-inf", cutoff)
        pipe.zcard(key)
        _, count = pipe.execute()

        if count >= self.max_events:
            return False

        self.r.zadd(key, {str(timestamp): timestamp})
        self.r.expire(key, max(int(self.window) + 1, 1))
        return True
