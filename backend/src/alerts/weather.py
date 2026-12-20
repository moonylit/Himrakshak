"""Rain (or snow) and thick fog in the same forecast hours as the frost check,
and the lines that tell the farmer about them in their language.

Both come from the hourly Open-Meteo data forecast.py already fetches:
  rain  -> the hours add up to RAIN_MM millimetres of precipitation or more
  fog   -> any hour has weather code 45/48 (fog) or visibility under FOG_VISIBILITY_M
Missing or null values count as "no rain" / "no fog", never as an error.
"""
from datetime import datetime

from whatsapp import i18n

RAIN_MM = 5.0
FOG_CODES = {45, 48}
FOG_VISIBILITY_M = 1000


def _column(forecast, name, length):
    values = (forecast.get("hourly") or {}).get(name) or []
    return list(values) + [None] * (length - len(values))


def window_weather(forecast, start, end):
    """(rain_mm, fog) for the hours in [start, end]."""
    times = (forecast.get("hourly") or {}).get("time") or []
    rain = _column(forecast, "precipitation", len(times))
    codes = _column(forecast, "weather_code", len(times))
    visibility = _column(forecast, "visibility", len(times))
    rain_mm, fog = 0.0, False
    for stamp, mm, code, seen in zip(times, rain, codes, visibility):
        if not start <= datetime.fromisoformat(stamp) <= end:
            continue
        rain_mm += float(mm or 0)
        if code in FOG_CODES or (seen is not None and float(seen) < FOG_VISIBILITY_M):
            fog = True
    return round(rain_mm, 1), fog


def has_news(farm):
    return bool(farm.get("rain") or farm.get("fog"))


def lines(farm, lang):
    """The rain and fog lines for this farm in `lang` (empty when neither)."""
    out = []
    if farm.get("rain"):
        out.append(i18n.t(lang, "rain_line", mm=f"{round(float(farm.get('rainMm') or 0)):d}"))
    if farm.get("fog"):
        out.append(i18n.t(lang, "fog_line"))
    return out
