import json
from datetime import datetime
from pathlib import Path

import pytest

from alerts import forecast
from alerts.forecast import IST

FIXTURES = Path(__file__).parent / "fixtures"
EVENING = datetime(2026, 12, 17, 19, 0, tzinfo=IST)
FARM = {"farmId": "f1", "name": "Gurpreet", "village": "Moga", "crop": "potato", "lat": 30.8, "lon": 75.2}


def load(name):
    return json.loads((FIXTURES / name).read_text())


@pytest.mark.parametrize("fixture, expected_min, expected_level", [
    ("forecast_minus1.json", -1.0, "severe"),
    ("forecast_1_5.json", 1.5, "risk"),
    ("forecast_4.json", 4.0, "safe"),
])
def test_fixture_classification(fixture, expected_min, expected_level):
    result = forecast.build_result(FARM, load(fixture), now=EVENING)
    assert result["minTempC"] == expected_min
    assert result["level"] == expected_level
    assert result["date"] == "2026-12-17"
    assert result["farmId"] == "f1" and result["village"] == "Moga"  # farm data preserved


@pytest.mark.parametrize("temp, level", [
    (-5, "severe"), (0, "severe"), (0.1, "risk"), (2, "risk"), (2.1, "safe"), (10, "safe"),
])
def test_classify_boundaries(temp, level):
    assert forecast.classify(temp) == level


def _series(pairs):
    return {"hourly": {"time": [p[0] for p in pairs], "temperature_2m": [p[1] for p in pairs]}}


def test_window_boundaries_inclusive_6pm_and_8am():
    start, end, _ = forecast.night_window(EVENING)
    data = _series([
        ("2026-12-17T17:00", -9),   # before 6 PM: ignored
        ("2026-12-17T18:00", 3),    # 6 PM: included
        ("2026-12-18T08:00", 1),    # 8 AM: included
        ("2026-12-18T09:00", -9),   # after 8 AM: ignored
    ])
    assert forecast.tonight_min(data, start, end) == 1


def test_values_just_outside_window_do_not_count():
    start, end, _ = forecast.night_window(EVENING)
    data = _series([("2026-12-17T17:00", -9), ("2026-12-18T09:00", -9), ("2026-12-17T20:00", 5)])
    assert forecast.tonight_min(data, start, end) == 5


def test_null_temperatures_skipped_and_empty_window_raises():
    start, end, _ = forecast.night_window(EVENING)
    assert forecast.tonight_min(_series([("2026-12-17T20:00", None), ("2026-12-17T21:00", 4)]), start, end) == 4
    with pytest.raises(ValueError):
        forecast.tonight_min(_series([("2026-12-17T20:00", None)]), start, end)


def test_malformed_response_raises():
    start, end, _ = forecast.night_window(EVENING)
    with pytest.raises(ValueError):
        forecast.tonight_min({"nope": 1}, start, end)


def test_date_uses_ist_not_utc():
    # 00:30 IST on the 18th is still the 17th in UTC; IST date must win.
    from datetime import timezone
    utc_now = datetime(2026, 12, 17, 19, 0, tzinfo=timezone.utc)  # = 00:30 IST on the 18th
    start, end, date = forecast.night_window(utc_now)
    assert date == "2026-12-18"
    assert start == datetime(2026, 12, 18, 18, 0) and end == datetime(2026, 12, 19, 8, 0)


def test_handler_calls_open_meteo_and_raises_on_failure(monkeypatch):
    seen = {}
    original = forecast.build_result

    def fake_fetch(lat, lon):
        seen["args"] = (lat, lon)
        return load("forecast_1_5.json")

    monkeypatch.setattr(forecast, "fetch_forecast", fake_fetch)
    monkeypatch.setattr(forecast, "build_result", lambda farm, data, now=None: original(farm, data, now=EVENING))
    assert forecast.handler(FARM)["level"] == "risk"
    assert seen["args"] == (30.8, 75.2)

    def boom(lat, lon):
        raise TimeoutError("timed out")

    monkeypatch.setattr(forecast, "fetch_forecast", boom)
    with pytest.raises(TimeoutError):
        forecast.handler(FARM)


def test_fetch_forecast_url_and_timeout(monkeypatch):
    captured = {}

    class Resp:
        def read(self): return b'{"hourly": {"time": [], "temperature_2m": []}}'
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(request, timeout):
        captured["url"], captured["timeout"] = request.full_url, timeout
        return Resp()

    monkeypatch.setattr(forecast.urllib.request, "urlopen", fake_urlopen)
    forecast.fetch_forecast(30.8165, 75.1717)
    assert captured["timeout"] == 5
    for part in ("latitude=30.8165", "longitude=75.1717", "hourly=temperature_2m",
                 "timezone=Asia%2FKolkata", "forecast_days=2"):
        assert part in captured["url"]
