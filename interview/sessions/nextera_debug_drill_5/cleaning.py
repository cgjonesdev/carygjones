"""
Reading cleanup for the grid analytics pipeline.

Meters occasionally send bad readings: a missing value (None) or a negative
kWh from a sensor glitch. Those must be dropped before we compute anything.
"""


def drop_invalid(readings):
    """Remove readings whose kwh is None or negative. Returns the cleaned list."""
    corrected = []
    for r in readings:
        if r["kwh"] is None or r["kwh"] < 0:
            continue
        corrected.append(r)
    return corrected


def peak(readings):
    """Return the valid reading with the highest kWh."""
    cleaned = drop_invalid(readings)
    return max(cleaned, key=lambda r: r["kwh"])
