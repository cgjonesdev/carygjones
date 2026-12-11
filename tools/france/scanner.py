"""Scan Indeed France (and helpers for the France protocol). Does not write applications."""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any

import requests

INDEED_GRAPHQL_URL = "https://apis.indeed.com/graphql"

INDEED_FR_HEADERS = {
    "Host": "apis.indeed.com",
    "content-type": "application/json",
    "indeed-api-key": "161092c2017b5bbab13edb12461a62d5a833871e7cad6d9d475304573de67ac8",
    "accept": "application/json",
    "indeed-locale": "en-FR",
    "accept-language": "en-FR,en;q=0.9,fr;q=0.8",
    "user-agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Indeed App 193.1"
    ),
    "indeed-app-info": "appv=193.1; appid=com.indeed.jobsearch; osv=16.6.1; os=ios; dtype=phone",
    "indeed-co": "FR",
}

JOB_SEARCH_QUERY = """
query GetJobData {{
  jobSearch(
    {what}
    {location}
    limit: {limit}
    {cursor}
    sort: RELEVANCE
    filters: {{
      date: {{
        field: "dateOnIndeed",
        start: "{days}"
      }}
    }}
  ) {{
    pageInfo {{ nextCursor }}
    results {{
      job {{
        key
        title
        datePublished
        description {{ html }}
        location {{
          city
          admin1Code
          countryCode
          formatted {{ short long }}
        }}
        compensation {{
          estimated {{
            currencyCode
            baseSalary {{
              unitOfWork
              range {{ ... on Range {{ min max }} }}
            }}
          }}
        }}
        attributes {{ key label }}
        employer {{ name }}
      }}
    }}
  }}
}}
"""

DEFAULT_SEARCHES: list[tuple[str, str]] = [
    ("python backend", "France"),
    ("senior python", "France"),
    ("développeur python", "France"),
    ("python django", "France"),
    ("python fastapi", "France"),
    ("software engineer python", "France"),
    ("python remote", "France"),
    ("backend engineer", "Télétravail"),
]

SCORE_KEYWORDS: list[tuple[str, int]] = [
    ("python", 12),
    ("django", 10),
    ("fastapi", 10),
    ("flask", 8),
    ("backend", 8),
    ("software engineer", 8),
    ("développeur", 4),
    ("fullstack", 6),
    ("full stack", 6),
    ("full-stack", 6),
    ("microservice", 8),
    ("aws", 8),
    ("gcp", 6),
    ("kubernetes", 6),
    ("postgresql", 6),
    ("postgres", 6),
    ("llm", 6),
    ("api", 4),
    ("senior", 6),
    ("confirmé", 4),
    ("staff", 4),
    ("principal", 4),
    ("docker", 4),
]

SKIP_TITLE = (
    "stage ",
    "stagiaire",
    "internship",
    "alternance",
    "apprenti",
    "graduate",
    "junior",
    "sales engineer",
    "account executive",
)

SKIP_BLOB = (
    "warehouse",
    "driver",
    "nurse",
    "retail",
    "cashier",
    "security guard",
    "forklift",
    "cleaning",
    "housekeeper",
    "sales associate",
)

ESN_RE = re.compile(
    r"sopra|inetum|nexton|jems|\bsii\b|talan|capgemini|accenture|atos|alten|"
    r"hn services|potentiel it|ami consulting|sthree|silkhom|octopus it|"
    r"lehibou|yunik|talents handicap|groupe talents",
    re.I,
)

REMOTE_RE = re.compile(
    r"\bremote\b|télétravail|teletravail|full remote|full-remote|"
    r"work from home|\bwfh\b|distributed",
    re.I,
)
FRANCE_ONLY_RE = re.compile(
    r"remote from france|france only|france uniquement|bas[ée]e? en france|"
    r"résidant en france|contrat de travail français|eligible to work in france|"
    r"must be.{0,40}france",
    re.I,
)
WW_REMOTE_RE = re.compile(
    r"remote anywhere|worldwide|work from anywhere|anywhere in the world|"
    r"fully remote worldwide",
    re.I,
)
HYBRID_RE = re.compile(r"\bhybrid\b|hybride", re.I)


def strip_html(html: str) -> str:
    text = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", text).strip()


def format_location(job: dict[str, Any]) -> str:
    loc = job.get("location") or {}
    formatted = loc.get("formatted") or {}
    short = (formatted.get("short") or formatted.get("long") or "").strip()
    if short:
        return short
    parts = [loc.get("city"), loc.get("admin1Code"), loc.get("countryCode")]
    return ", ".join(p for p in parts if p)


def format_salary(job: dict[str, Any]) -> str | None:
    comp = job.get("compensation") or {}
    est = comp.get("estimated") or {}
    base = est.get("baseSalary") or {}
    rng = base.get("range") or {}
    unit = base.get("unitOfWork") or ""
    currency = est.get("currencyCode") or "EUR"
    min_val = rng.get("min")
    max_val = rng.get("max")
    if min_val and max_val:
        return f"{min_val:,.0f}–{max_val:,.0f} {currency} ({unit})"
    if min_val:
        return f"{min_val:,.0f}+ {currency} ({unit})"
    return None


def heuristic_score(title: str, description: str) -> int:
    blob = f"{title} {description}".lower()
    for bad in SKIP_BLOB:
        if bad in blob:
            return 25
    score = 40
    for keyword, weight in SCORE_KEYWORDS:
        if keyword in blob:
            score += weight
    if REMOTE_RE.search(blob):
        score += 4
    return min(95, score)


def classify_work(title: str, description: str, location: str, attrs: list[str]) -> str:
    blob = f"{title} {description} {location} {' '.join(attrs)}".lower()
    labels = " ".join(attrs).lower()
    if WW_REMOTE_RE.search(blob):
        mode = "remote-worldwide"
    elif HYBRID_RE.search(blob):
        mode = "hybrid"
    elif REMOTE_RE.search(blob) or "télétravail" in labels or "remote" in labels:
        mode = "remote"
    else:
        mode = "onsite"
    if mode == "remote" and (FRANCE_ONLY_RE.search(blob) or "france" in blob):
        mode = "remote-france"
    return mode


def is_esn(company: str, title: str = "") -> bool:
    return bool(ESN_RE.search(company or "") or ESN_RE.search(title or ""))


def _days_old() -> str:
    days = os.environ.get("FRANCE_DAYS_OLD", "14").strip()
    return f"{days}d" if days.isdigit() else days


def graphql_search(
    term: str,
    location: str,
    *,
    cursor: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    term_esc = term.replace('"', '\\"')
    loc_esc = location.replace('"', '\\"')
    query = JOB_SEARCH_QUERY.format(
        what=f'what: "{term_esc}"' if term else "",
        location=(
            f'location: {{where: "{loc_esc}", radius: 400, radiusUnit: KILOMETERS}}'
            if location
            else ""
        ),
        limit=limit,
        cursor=f'cursor: "{cursor}"' if cursor else "",
        days=_days_old(),
    )
    resp = requests.post(
        INDEED_GRAPHQL_URL,
        headers=INDEED_FR_HEADERS,
        json={"query": query},
        timeout=45,
    )
    if not resp.ok:
        raise RuntimeError(f"Indeed FR GraphQL HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    if data.get("errors"):
        raise RuntimeError(f"Indeed FR GraphQL error: {data['errors']}")
    return data["data"]["jobSearch"]


def _row_from_job(job: dict[str, Any], query: str) -> dict[str, Any] | None:
    key = job.get("key")
    title = job.get("title") or ""
    if not key:
        return None
    title_l = title.lower()
    if any(s in title_l for s in SKIP_TITLE):
        return None
    desc = strip_html((job.get("description") or {}).get("html") or "")
    attrs = [a.get("label") or "" for a in (job.get("attributes") or [])]
    location = format_location(job)
    company = (job.get("employer") or {}).get("name") or "Unknown"
    return {
        "key": key,
        "title": title,
        "company": company,
        "location": location,
        "salary": format_salary(job),
        "score": heuristic_score(title, desc),
        "work_mode": classify_work(title, desc, location, attrs),
        "is_esn": is_esn(company, title),
        "attrs": attrs[:8],
        "datePublished": job.get("datePublished"),
        "url": f"https://fr.indeed.com/viewjob?jk={key}",
        "excerpt": desc[:280],
        "query": query,
    }


def run_france_indeed_scan(
    *,
    max_per_query: int = 50,
    searches: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    searches = searches or DEFAULT_SEARCHES
    jobs: dict[str, dict[str, Any]] = {}
    fetch_errors: list[str] = []

    for term, loc in searches:
        cursor: str | None = None
        fetched = 0
        while fetched < max_per_query:
            try:
                page = graphql_search(
                    term, loc, cursor=cursor, limit=min(25, max_per_query - fetched)
                )
            except Exception as exc:
                fetch_errors.append(f"{term} @ {loc}: {exc}")
                break
            results = page.get("results") or []
            if not results:
                break
            fetched += len(results)
            for row in results:
                parsed = _row_from_job(row.get("job") or {}, f"{term} · {loc}")
                if parsed and parsed["key"] not in jobs:
                    jobs[parsed["key"]] = parsed
            cursor = (page.get("pageInfo") or {}).get("nextCursor")
            if not cursor:
                break

    ranked = sorted(jobs.values(), key=lambda j: (-j["score"], j["title"]))
    modes = dict(Counter(j["work_mode"] for j in ranked))
    return {
        "phase": "france_scan",
        "board": "Indeed France",
        "jobs_found": len(ranked),
        "modes": modes,
        "queries": searches,
        "jobs": ranked,
        "fetch_errors": fetch_errors,
        "finished_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan Indeed France for Python/backend roles.")
    parser.add_argument(
        "--out",
        type=Path,
        help="Write full JSON results to this path.",
    )
    parser.add_argument("--max-per-query", type=int, default=50)
    args = parser.parse_args()
    result = run_france_indeed_scan(max_per_query=args.max_per_query)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
    print(
        f"TOTAL {result['jobs_found']} modes {result['modes']} errors {result['fetch_errors']}"
    )
    for job in result["jobs"][:30]:
        print(
            f"{job['score']:2d} | {job['work_mode']:16s} | {job['title'][:55]:55s} | "
            f"{job['company'][:24]:24s} | {job['location'][:20]}"
        )
    return 0 if not result["fetch_errors"] or result["jobs_found"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
