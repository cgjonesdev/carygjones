"""Site kWh readings aggregator — intentionally imperfect for interview practice."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Tuple


Reading = Tuple[str, str, float]  # site_id, iso_timestamp, kwh


def parse_ts(iso_timestamp: str) -> datetime:
    """Parse ISO timestamps; treat naive strings as UTC."""
    ts = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts


def daily_totals(readings: Iterable[Reading]) -> List[Tuple[str, str, float]]:
    """
    Sum kWh per (site_id, UTC calendar date).
    Return list of (site_id, YYYY-MM-DD, total_kwh) sorted by site then date.
    """
    buckets: Dict[Tuple[str, str], float] = defaultdict(float)

    for site_id, iso_timestamp, kwh in readings:
        day = parse_ts(iso_timestamp).date().isoformat()
        buckets[(site_id, day)] += float(kwh)

    rows = [(site, day, total) for (site, day), total in buckets.items()]
    rows.sort(key=lambda r: (r[0], r[1]))  # intentional bug for the drill
    return rows