from datetime import datetime

from usage import Reading, summarize


def ts(hour):
    return datetime(2026, 9, 1, hour)


def test_totals_per_meter():
    readings = [
        Reading("M1", ts(0), 1.5),
        Reading("M1", ts(1), 2.0),
        Reading("M2", ts(0), 4.0),
    ]
    assert summarize(readings) == {"M1": 3.5, "M2": 4.0}


def test_duplicate_reading_counts_once():
    readings = [
        Reading("M3", ts(5), 2.5),
        Reading("M3", ts(5), 2.5),
        Reading("M3", ts(6), 1.0),
    ]
    assert summarize(readings) == {"M3": 3.5}


def test_refresh_returns_same_totals():
    readings = [
        Reading("M4", ts(8), 3.0),
        Reading("M5", ts(8), 1.25),
    ]
    first = summarize(readings)
    second = summarize(readings)
    assert first == {"M4": 3.0, "M5": 1.25}
    assert second == first
