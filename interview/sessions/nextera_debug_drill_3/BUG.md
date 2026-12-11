# Spoiler — only after you’ve debugged

**Failing tests:** ones that include **modern-only** txn ids (`d`, `z`, `b` in order test).

**Root cause:** The second loop marks modern-only ids as `seen` but never appends them to `mismatched`. Legacy-only and amount mismatches work; modern-only is dropped.

**Fix** (in the modern loop):

```python
for txn, amt in modern:
    if txn in seen:
        continue
    seen.add(txn)
    if txn not in legacy_map:
        mismatched.append(txn)
    elif legacy_map[txn] != amt:
        mismatched.append(txn)
```

(Or simpler for modern-only-only path: `mismatched.append(txn)` once you’ve skipped already-seen, since amount mismatches for shared ids were already handled in the legacy pass.)

**Owner follow-ups:** typed rows, duplicate txn_id policy, cents vs dollars, streaming large ledgers, metrics on mismatch counts.
