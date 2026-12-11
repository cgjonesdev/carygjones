from cleaning import drop_invalid, peak


def test_drops_single_negative():
    readings = [
        {"meter_id": "M1", "kwh": 2.0},
        {"meter_id": "M1", "kwh": -1.0},
        {"meter_id": "M1", "kwh": 3.0},
    ]
    assert [r["kwh"] for r in drop_invalid(readings)] == [2.0, 3.0]


def test_drops_back_to_back_bad_readings():
    readings = [
        {"meter_id": "M2", "kwh": 1.5},
        {"meter_id": "M2", "kwh": -4.0},
        {"meter_id": "M2", "kwh": None},
        {"meter_id": "M2", "kwh": 2.5},
    ]
    assert [r["kwh"] for r in drop_invalid(readings)] == [1.5, 2.5]


def test_peak_ignores_negative():
    readings = [
        {"meter_id": "M3", "kwh": 4.0},
        {"meter_id": "M3", "kwh": -9.0},
        {"meter_id": "M3", "kwh": 6.5},
    ]
    assert peak(readings)["kwh"] == 6.5
