# NextEra debug drill 3

Different bug class than drills 1–2 (not sort order, not `>` vs `>=`).

Same interview shape:

1. Failing test → root cause before fix (talk out loud).
2. Fix only what’s broken.
3. Own / improve → production-ready.

```bash
cd interview/sessions/nextera_debug_drill_3
python3 -m pytest test_reconcile.py -v --rootdir=.
```

Do **not** open `BUG.md` until after you’ve debugged.
