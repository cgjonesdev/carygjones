# Spoiler — only after you’ve debugged

**Failing test:** `test_rate_limiter_sliding_window` (third call at t=6 should be False)

**Root cause:** capacity check uses `>` instead of `>=`:

```python
if len(recent) > self.max_events:  # wrong
if len(recent) >= self.max_events:  # correct — already full before accepting another
```

With `max_events=2`, after two accepts `len == 2`. `2 > 2` is False, so a third event slips through.

**Fix:** `if len(recent) >= self.max_events: return False`

**Owner follow-ups:**
- Drop or wire `normalize_site_id` (dead code smell)
- Document inclusive/exclusive window edge at exact cutoff
- Bound memory (deque + maxlen strategy or prune on read only)
- Metrics: accept/reject counts per site
- Thread-safety if multi-worker
