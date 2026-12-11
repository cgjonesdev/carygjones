from load_profile import hourly_profile, peak_hour


def test_single_meter_buckets_by_hour():
    readings = [
        {"meter_id": "M1", "hour": 5, "kwh": 2.0},
        {"meter_id": "M1", "hour": 5, "kwh": 1.0},
        {"meter_id": "M1", "hour": 18, "kwh": 4.0},
    ]
    profile = hourly_profile(readings, ["M1"])
    assert profile["M1"][5] == 3.0
    assert profile["M1"][18] == 4.0


def test_each_meter_has_its_own_profile():
    readings = [
        {"meter_id": "M1", "hour": 5, "kwh": 2.0},
        {"meter_id": "M2", "hour": 5, "kwh": 3.0},
    ]
    profile = hourly_profile(readings, ["M1", "M2"])
    assert profile["M1"][5] == 2.0
    assert profile["M2"][5] == 3.0


def test_peak_hour():
    readings = [
        {"meter_id": "M3", "hour": 7, "kwh": 1.0},
        {"meter_id": "M3", "hour": 19, "kwh": 6.0},
    ]
    profile = hourly_profile(readings, ["M3"])
    assert peak_hour(profile, "M3") == 19
