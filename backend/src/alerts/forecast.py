"""Step: fetch tonight's forecast for one farm and classify frost risk.

Tonight = 18:00 IST today .. 08:00 IST tomorrow (both inclusive, hourly data).
  min <= 0      -> severe
  0 < min <= 2  -> risk
  min > 2       -> safe

Any failure raises, so Step Functions can retry the task.
"""
import json
import logging
import urllib.parse
import urllib.request
from datetime import datetime, time, timedelta, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 5

# India has no DST, so a fixed offset is exact and needs no tzdata package.
IST = timezone(timedelta(hours=5, minutes=30), name="IST")

WINDOW_START = time(18, 0)
WINDOW_END = time(8, 0)


def classify(min_temp_c):
    if min_temp_c <= 0:
        return "severe"
    if min_temp_c <= 2:
        return "risk"
    return "safe"


def night_window(now=None):
    """Return (start, end, ist_date_string) as naive IST datetimes for tonight."""
    now_ist = (now or datetime.now(IST)).astimezone(IST)
    today = now_ist.date()
    start = datetime.combine(today, WINDOW_START)
    end = datetime.combine(today + timedelta(days=1), WINDOW_END)
    return start, end, today.isoformat()


def tonight_min(forecast, start, end):
    """Lowest hourly temperature in [start, end]. Raises ValueError if none."""
    try:
        times = forecast["hourly"]["time"]
        temps = forecast["hourly"]["temperature_2m"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Unexpected Open-Meteo response shape: {exc}") from exc

    in_window = []
    for stamp, temp in zip(times, temps):
        if temp is None:
            continue
        # Open-Meteo returns local (IST) timestamps like "2026-12-17T18:00".
        when = datetime.fromisoformat(stamp)
        if start <= when <= end:
            in_window.append(float(temp))
    if not in_window:
        raise ValueError("No hourly temperatures found in tonight's window")
    return min(in_window)


def fetch_forecast(lat, lon):
    query = urllib.parse.urlencode({
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m",
        "timezone": "Asia/Kolkata",
        "forecast_days": 2,
    })
    request = urllib.request.Request(
        f"{OPEN_METEO_URL}?{query}", headers={"User-Agent": "himrakshak-frost-alerts"}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def build_result(farm, forecast, now=None):
    start, end, date = night_window(now)
    min_temp = round(tonight_min(forecast, start, end), 1)
    return {**farm, "date": date, "minTempC": min_temp, "level": classify(min_temp)}


def handler(event, context=None):
    farm = event
    forecast = fetch_forecast(farm["lat"], farm["lon"])
    result = build_result(farm, forecast)
    logger.info("forecast farmId=%s minTempC=%s level=%s",
                farm.get("farmId"), result["minTempC"], result["level"])
    return result
