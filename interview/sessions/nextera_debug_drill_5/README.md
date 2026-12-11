# NextEra debug drill 5 (Wed Sep 30 AM — 25 min cap)

New bug class (not sort order, `>=`, skipped loop, ordering, or mutable default).

**Process — start from pytest, not the code:**

1. Run pytest. Read the `FAILED` line: **which** test?
2. Read that test: what input, what **expected**, what **actual**?
3. Compare expected vs actual: what exactly is different?
4. Only now open the code. Hypothesis out loud → confirm → smallest fix.

```bash
cd interview/sessions/nextera_debug_drill_5
python3 -m pytest test_cleaning.py -v --rootdir=.
```
