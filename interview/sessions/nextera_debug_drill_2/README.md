# NextEra debug drill 2

Same interview shape as drill 1:

1. Find why the failing test fails (talk out loud).
2. Fix root cause only.
3. Then: improve / own / production-ready.

```bash
cd interview/sessions/nextera_debug_drill_2
python3 -m pytest test_rate_limiter.py -v --rootdir=.
```

Do **not** open `BUG.md` until after you’ve debugged.

## Redis-backed limiter (multi-instance)

Same `allow(site_id, timestamp)` API using sorted sets + `ZREMRANGEBYSCORE`.
Lua script makes prune → count → add atomic.

```bash
docker run --rm -p 6379:6379 redis:7
pip install redis
python3 -m pytest test_redis_limiter.py -v --rootdir=.
```

Files: `redis_limiter.py`, `test_redis_limiter.py`  
Interview line: in-process → `Lock`; multi-task → Redis sorted set + Lua.
