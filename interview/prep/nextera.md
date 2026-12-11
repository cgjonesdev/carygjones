# NextEra Energy — Interview Prep

**Week plan (open this daily):** [`nextera_week_plan.md`](./nextera_week_plan.md)

---

**Phone screen:** Thu Sep 10, 2026 · Michael Gonzales (US Tech) — went well  
**Technical screen:** **Wed Sep 30, 2026 · 3:00–3:45 PM Central** (= **1:00–1:45 PM Pacific**)  
**Title:** NEA Contractor Tech Screen - Cary Jones  
**Interviewer:** Ben Stelmach · Ben.Stelmach@fpl.com (FPL / NextEra)  
**Team:** NextEra Analytics · Jake’s Principal/Lead engineers (per Dinesh Koraboina, Sep 17)  
**Teams:** https://teams.microsoft.com/meet/220057723582770?p=gEkVwfcmcPZS8lGaaE  
**Meeting ID:** 220 057 723 582 770 · **Passcode:** WH9zV3ur  
**Dial-in:** +1 786-633-4199,,802662961#  

**Intel (Dinesh):** collaborative engineering discussion ~45–60 min — **not** gotcha LeetCode.  
Gmail: “Final interview inputs with NextEra Energy” (`1a0b04c4096cca58`).

---

## What they evaluate

1. **Debug** — small Python app + failing unit test; narrate; root cause before fix  
2. **Own / improve** — design, types, tests, errors, maintainability  
3. **Production-ready** — CI/CD, Docker, AWS/GCP, monitoring, logging, auth, DB, IaC  
4. **AI workflow** — Cursor/Copilot as productivity; you still review  

**Offer winners:** judgment, ownership, clear communication — not fastest puzzle solvers.

---

## Materials

| | Path |
|---|---|
| **7-day plan** | `interview/prep/nextera_week_plan.md` |
| **Cram sheet (1 page)** | `interview/prep/nextera_cram.html` / `.pdf` |
| Full prep (this file) | `interview/prep/nextera.html` / `.pdf` |
| Debug drill 1 | `interview/sessions/nextera_debug_drill/` |
| Debug drill 2 + Redis | `interview/sessions/nextera_debug_drill_2/` |
| Working limiter | `code_test.py` (top) |
| Resume | `applications/nextera/resume.pdf` |

---

## Concurrency / Redis (limiter)

- **One process:** `threading.Lock` around `allow`  
- **Many tasks:** Redis sorted set per site — `ZREMRANGEBYSCORE` prune, `ZCARD`, `ZADD`; Lua for atomic check+add  
- See `interview/sessions/nextera_debug_drill_2/redis_limiter.py`

---

## Pitch bullets (glance)

- Cary · Sr SWE · 15+ yrs · Python backends · SQL · AWS/GCP · legacy modernization  
- Disney: financial reporting · $10M+/day · 99.99% · batch 8h → 45m  
- CVS: monolith → domain boundaries · Docker integration tests  
- Fidelity: Django REST · automation 4h → 10m  
- Consulting: ECS/Fargate · schema → API → CI/CD → prod  
- AI: Cursor/Copilot · review + tests owned · not ML research  

## Stories

- **Disney** — scale / SQL / AWS  
- **CVS** — legacy modernization  
- **Fidelity** — APIs / automation  

## Disney STAR — month-end 8h → 45m

- **S:** Payment processing team. Month-end batch = monolith of SQL functions; even DBAs only touched what the disbursement office asked for. ~8 hours.
- **T:** Managers were already whispering about modernizing; I pitched an API + lightweight frontend UI.
- **A:** I built the backend modeling — parallelized the hub-and-spoke data pulls (Jira, Airtable, costing, …) with the API coordinating, instead of one giant sequential SQL chain.
- **R:** ~3 months → month-end processing 8h → 45m; team could see/rerun it in the UI instead of asking a DBA.
- **Say “co-architected / built the backend modeling with the team”** — matches resume.

**Probe: why 8 hours?**
> “Two layers. First, sequential scans on big tables. Then chains of SQL functions joining and collating that data to run the business logic. The end product was a pivot table costing used to generate month-end numbers for every team.”

**Probe: how did you prove the numbers matched?**
> “We validated against the legacy output. Our system’s numbers matched the old pivot table at every level — whole company, groups, teams, and individuals.”

**Probe: what did you do about it?**
> “We moved the joining and collating out of SQL. The functions weren’t object-aware — they needed extra logic just to track what was being compared to what, and had to store those associations for later steps. In the API backend, each object had its own id and references to related objects, so comparisons happened at the object level.”

**Likely pushback: “Isn’t moving joins out of the database usually slower?”**
> “It would be if we queried row by row — that’s N+1. We pulled each source once, in parallel, built objects keyed by id, and then comparisons were lookups in memory instead of repeated scans and stored intermediate associations.”

**Probe: how did you run the comparison?**
> “The dashboard was built to replace the pivot table, so every step the costing manager did by hand was built in, with the same queries at the same granularity. He was our UAT. Not being technical made him an even better tester — he just wanted to see that it worked. He checked it against his own numbers until he was fully satisfied.”

**If asked “was any of it automated?” / “what would you do now?”**
> “Past month-end outputs were kept as snapshots in a separate PostgreSQL database, so we had known-good numbers to compare against. Today I’d wire that diff into CI so every change is checked automatically, not just at UAT.”

(Don’t claim it moved into the web app — I left before the end.)

## Own / improve — legacy review lessons (Sat Sep 26)

**Rank:** money & security → correctness (reruns, failures) → performance → readability.

- **SQL injection:** `+`, `%`, and **f-strings** all glue values into SQL → injectable. Fix: parameterized `execute(sql, params)` — sqlite `?`, psycopg2 `%s` **passed as 2nd arg**, never quoted. Tell: `%`/`+` between SQL and values = glued; `,` = safe.
- **Secrets:** hardcoded password → Secrets Manager / env, rotate (it's in git history).
- **Idempotency:** reruns double-bill → unique `(site_id, month)` + upsert.
- **Swallowed errors:** bare `except` / `except: pass` → catch specific, log with context (`logger.exception`), alert.
- **Money:** floats drift (`0.1+0.2`, `round(2.675,2)=2.67`) → `Decimal` for math, store integer cents.
- **Perf:** N+1 per-site queries → one `GROUP BY`; `substr(ts,…)` defeats the index → range filter.

**Modernize safely:** characterization tests on a fixture DB → injectable DB path + dry-run → small reviewed PRs → shadow-run old vs new and diff invoices → cut over with alerts + old job ready.  
**Line:** “Git can revert code; it can’t un-bill a customer.”

## Production-ready checklist (say with examples)

CI/CD · Docker · ECR · ECS/Fargate + ALB · CloudWatch · Secrets Manager · staged rollback · Redis if shared state  

## AI one-liner

Cursor to scaffold tests / review structure; I validate with pytest and own the merge.

## AI workflow story — empty grocery list in prod (trading app, Sep 24)

**Facts:** Sanic + Redis on Render, built with Cursor agents · `AGENTS.md` rules (never touch `.env`, commit only when asked, minimal diffs, PR per domain) · commits `3aa36ad` (fix) + `36d42a5` (test)

- **Found:** I opened the app in prod → grocery list empty
- **Symptom:** `/api/groceryitems` + `/api/grocerystores` → 500
- **Root cause:** Redis `sort_order` mixed int (`0`) and str (`'1'`) from legacy rows → Python 3 `TypeError` in `rows.sort()`
- **Fix:** `grocery_sort_order_key()` — coerce to int, fall back to 9999
- **Why tests missed it:** suite covered helpers, not the handler's sort path with realistic data
- **Regression test:** agent added one calling the real handlers with mixed-type rows

**Say it (~60 sec):**
> Recent work: a Python Sanic app on Redis, deployed on Render, built with Cursor agents under an AGENTS.md I wrote — never touch secrets, commit only when I ask, minimal diffs, PR per domain.
> Example: I opened the app in production and the grocery list was empty, even though tests were green. The endpoints were 500ing. Redis had `sort_order` as an int on some rows and a string on others, and Python 3 can't sort mixed types. The fix was small — coerce the key safely.
> The lesson was why tests missed it: they covered helpers, not the handler with realistic data. The agent added a regression test on the real handler, and what I check now is that tests hit the layer that actually broke. Green tests aren't proof — I verify in the running app.

**If Ben asks “what did you do vs the AI?”**
> I noticed the failure in the running app, directed the investigation, and reviewed and merged the fix. The agent wrote the code and the regression test. My job is judgment: is the root cause right, does the test cover the failing path, is the diff minimal.
