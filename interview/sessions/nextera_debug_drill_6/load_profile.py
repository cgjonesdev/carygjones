"""
Hourly load profiles for the grid analytics dashboard.

A profile is 24 buckets (hour 0-23) of total kWh for each meter.
Operators use it to spot each meter's peak hour.
"""


def hourly_profile(readings, meters):
    """Return {meter_id: [kWh for hours 0..23]} for every meter in `meters`."""
    profile = {m: [0.0] * 24 for m in meters}
    for r in readings:
        profile[r["meter_id"]][r["hour"]] += r["kwh"]
    return profile

def peak_hour(profile, meter_id):
    """Return the hour (0-23) with the highest load for one meter."""
    hours = profile[meter_id]
    return hours.index(max(hours))
