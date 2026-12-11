# NextEra debug drill 6 (Wed Sep 30 AM — 25 min cap)

New bug class (not sort order, `>=`, skipped loop, ordering, mutable default, or remove-while-iterating).

**Process — start from pytest, not the code:**

1. Run pytest. Read the `FAILED` line: **which** test?
2. Read that test: what input, what **expected**, what **actual**?
3. Compare expected vs actual: what exactly is different?
4. Only now open the code. Hypothesis out loud → confirm → smallest fix.

```bash
cd interview/sessions/nextera_debug_drill_6
python3 -m pytest test_load_profile.py -v --rootdir=.
```
