# NextEra — prep plan (pin this)

**Interview:** Wed Sep 30, 2026 · **1:00–1:45 PM Pacific** (3:00–3:45 PM Central)  
**Teams:** https://teams.microsoft.com/meet/220057723582770?p=gEkVwfcmcPZS8lGaaE  
**ID / pass:** `220 057 723 582 770` / `WH9zV3ur`  
**Interviewer:** Ben Stelmach (FPL) · NextEra Analytics / Jake’s team  

**Format (Dinesh):** debug failing test → own/improve → production-ready (+ AI workflow). Not LeetCode DP.

**Full prep:** `interview/prep/nextera.md` (+ `.html` / `.pdf`) · **Cram:** `interview/prep/nextera_cram.html` / `.pdf`  
**Drills:** `interview/sessions/nextera_debug_drill/` · `nextera_debug_drill_2/` (incl. Redis)

---

## Plan (reworked Mon Sep 28 — Sun missed)

| Day | Focus | Status |
|-----|-------|--------|
| **Thu Sep 24** | New debug app (different bug). Full Part 1–3 out loud | done — reconcile drill 3 |
| **Fri Sep 25** | Verbal only: slow SQL + production-ready checklist cold | done — Q1 SQL + Q2 prod-ready |
| **Sat Sep 26** | Legacy review + “own this code” on a messy snippet | done — `legacy_billing.py` (SQL injection, `?` params, floats → cents, tests-first modernization) |
| **Sun Sep 27** | ~~Pitch + STAR~~ | missed → moved to Mon |
| **Mon Sep 28** (~90 min) | **Pitch** 60–90 sec ×3 (timer) · **STAR** Disney 8h→45m, CVS, Fidelity ×2 each · **AI workflow story** ×2 | AI story done (trading grocery bug) · Disney STAR + 4 probes done · pitch skipped (3-line version on cram) · CVS/Fidelity optional |
| **Tue Sep 29** (~75 min) | ~~One short debug drill~~ done → drill 4 mutable default + own/improve (inputs, UTC, log dupes by region) · ~~Light SQL~~ done → range filter + GROUP BY/ORDER BY, dupes via GROUP BY meter_id, ts HAVING count(*) > 1, JOIN per region (LEFT JOIN … IS NULL for silent meters) · ~~Rebuild 1-page cram sheet~~ done Mon → `nextera_cram.html` · Test Teams audio/video/screen share | |
| **Wed Sep 30 AM** | Read cram sheet + pitch once · Teams link ready · **stop studying by noon PT** · interview 1:00 PM | |

### If time runs short, cut in this order
1. Light SQL (Fri already covered it verbally)
2. Second STAR rep per story
3. **Never cut:** pitch, Disney STAR, AI workflow story, the Teams test

### Already done (don’t redo from scratch)
- Debug drill 1 (readings / sort order)
- Rate limiter (logic, validation, metrics, `Lock`, Redis story + `redis_limiter.py`)
- Part 2/3 narrative for limiter
- Reconcile drill 3 (discovery order), slow SQL + prod-ready verbal
- Legacy review: ranked concerns + tests-first modernization answer

### Session menu (say when you open chat)
1. Debug drill 3  
2. Verbal drill (SQL / AWS / legacy)  
3. Pitch + STAR timed reps  
4. Restore/update cram sheet  

### Low priority
Inventing House Robber / Fibonacci under pressure
