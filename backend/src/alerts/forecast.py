"""Step: fetch the forecast for one farm and classify frost risk, and flag
rain and thick fog in the same hours (weather.py).

Two runs a day, each with its own window (both ends inclusive, hourly data):
  evening (6 PM run) = 18:00 IST today .. 08:00 IST tomorrow
  morning (6 AM run) = 06:00 IST today .. 08:00 IST tomorrow (the day and the night ahead)
The run passes "slot"; without it, a run before noon IST counts as morning.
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

from alerts import weather

logger = logging.getLogger()
logger.setLevel(logging.INFO)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 5

# India has no DST, so a fixed offset is exact and needs no tzdata package.
IST = timezone(timedelta(hours=5, minutes=30), name="IST")

WINDOW_START = time(18, 0)
WINDOW_END = time(8, 0)
MORNING_START = time(6, 0)
EVENING, MORNING = "evening", "morning"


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


def slot_for(slot=None, now=None):
    """The run's slot: the one it was given, else morning before noon IST."""
    if slot in (EVENING, MORNING):
        return slot
    now_ist = (now or datetime.now(IST)).astimezone(IST)
    return MORNING if now_ist.hour < 12 else EVENING


def window(slot, now=None):
    """(start, end, ist_date_string) as naive IST datetimes for this slot."""
    start, end, date = night_window(now)
    if slot == MORNING:
        start = datetime.combine(start.date(), MORNING_START)
    return start, end, date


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
        "hourly": "temperature_2m,precipitation,weather_code,visibility",
        "timezone": "Asia/Kolkata",
        "forecast_days": 2,
    })
    request = urllib.request.Request(
        f"{OPEN_METEO_URL}?{query}", headers={"User-Agent": "himrakshak-frost-alerts"}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def build_result(farm, forecast, now=None):
    slot = slot_for(farm.get("slot"), now)
    start, end, date = window(slot, now)
    min_temp = round(tonight_min(forecast, start, end), 1)
    rain_mm, fog = weather.window_weather(forecast, start, end)
    return {**farm, "date": date, "slot": slot, "minTempC": min_temp, "level": classify(min_temp),
            "rainMm": rain_mm, "rain": rain_mm >= weather.RAIN_MM, "fog": fog}


def handler(event, context=None):
    farm = event
    forecast = fetch_forecast(farm["lat"], farm["lon"])
    result = build_result(farm, forecast)
    logger.info("forecast farmId=%s slot=%s minTempC=%s level=%s rainMm=%s fog=%s",
                farm.get("farmId"), result["slot"], result["minTempC"], result["level"],
                result["rainMm"], result["fog"])
    return result
