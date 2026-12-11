"""
Meter usage summaries for the analytics dashboard.

The dashboard calls `summarize()` every time a user refreshes the page.
Meters sometimes resend a reading, so duplicates (same meter + timestamp)
must only be counted once.
"""

from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class Reading:
    meter_id: str
    ts: datetime
    kwh: float

def summarize(readings, seen=None):
    """Return total kWh per meter, counting duplicate readings once."""
    totals = {}
    seen = set()
    for r in readings:
        key = (r.meter_id, r.ts)
        if key in seen:
            continue
        seen.add(key)
        totals[r.meter_id] = totals.get(r.meter_id, 0) + r.kwh
    return totals