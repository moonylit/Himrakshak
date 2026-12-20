"""Rain, fog and the 6 AM morning run: forecast windows, the lines in every
language, and what the farmer gets on WhatsApp. No AWS, Meta or Sarvam calls."""
from datetime import datetime

import pytest

from alerts import advice, forecast, load_farms, notify_whatsapp, voice, weather
from alerts.forecast import IST
from whatsapp import deliver, i18n, texts
from test_languages import _registered_in, speech  # noqa: F401
from test_whatsapp import _alert_farm, aws, wa  # noqa: F401

MORNING = datetime(2026, 12, 17, 6, 0, tzinfo=IST)
EVENING = datetime(2026, 12, 17, 18, 0, tzinfo=IST)
FARM = {"farmId": "f1", "name": "Ayaan", "village": "Kaza", "crop": "potato", "lat": 32.2, "lon": 78.1}


def hourly(rows):
    """rows: (time, temp, mm, code, visibility)."""
    return {"hourly": {"time": [r[0] for r in rows], "temperature_2m": [r[1] for r in rows],
                       "precipitation": [r[2] for r in rows], "weather_code": [r[3] for r in rows],
                       "visibility": [r[4] for r in rows]}}


DAY = hourly([
    ("2026-12-17T05:00", -9, 30, 45, 10),      # before 6 AM: never counts
    ("2026-12-17T07:00", 4, 3, 61, 20000),     # morning hours only
    ("2026-12-17T12:00", 9, 2.5, 61, 20000),
    ("2026-12-17T20:00", 1.5, 0, 3, 24000),    # tonight
    ("2026-12-18T06:00", 2.5, 0, 45, 400),     # fog before dawn
    ("2026-12-18T09:00", -9, 40, 45, 10),      # after 8 AM: never counts
])


# --- slot and windows -----------------------------------------------------------

def test_slot_comes_from_the_run_or_the_time_of_day():
    assert forecast.slot_for("morning", EVENING) == "morning"
    assert forecast.slot_for("evening", MORNING) == "evening"
    assert forecast.slot_for(None, MORNING) == "morning"
    assert forecast.slot_for("bogus", EVENING) == "evening"


def test_morning_window_covers_the_day_and_the_night_ahead():
    start, end, date = forecast.window("morning", MORNING)
    assert (start, end, date) == (datetime(2026, 12, 17, 6), datetime(2026, 12, 18, 8), "2026-12-17")
    assert forecast.window("evening", MORNING)[0] == datetime(2026, 12, 17, 18)


def test_morning_run_counts_rain_and_fog_over_the_day_and_night():
    out = forecast.build_result({**FARM, "slot": "morning"}, DAY, now=MORNING)
    assert out["slot"] == "morning" and out["minTempC"] == 1.5 and out["level"] == "risk"
    assert out["rainMm"] == 5.5 and out["rain"] is True and out["fog"] is True


def test_evening_run_only_counts_tonight():
    out = forecast.build_result(FARM, DAY, now=EVENING)
    assert out["slot"] == "evening" and out["rainMm"] == 0 and out["rain"] is False
    assert out["fog"] is True  # visibility 400 m before dawn


def test_forecast_without_the_new_columns_means_no_rain_and_no_fog():
    data = {"hourly": {"time": ["2026-12-17T20:00"], "temperature_2m": [4]}}
    assert weather.window_weather(data, *forecast.window("evening", EVENING)[:2]) == (0.0, False)
    data["hourly"]["precipitation"] = [None]
    assert weather.window_weather(data, *forecast.window("evening", EVENING)[:2]) == (0.0, False)


def test_rain_below_the_threshold_is_not_news():
    data = hourly([("2026-12-17T20:00", 4, 4.9, 61, 20000)])
    out = forecast.build_result(FARM, data, now=EVENING)
    assert out["rainMm"] == 4.9 and out["rain"] is False and not weather.has_news(out)


def test_the_run_passes_its_slot_to_every_farm(monkeypatch):
    class Table:
        def scan(self, **_):
            return {"Items": [{"farmId": "a", "lat": 1, "lon": 2}, {"farmId": "b", "lat": 1, "lon": 2}]}
    monkeypatch.setattr(load_farms, "farms_table", lambda: Table())
    assert {f["slot"] for f in load_farms.handler({"slot": "morning"})["farms"]} == {"morning"}
    assert all("slot" not in f for f in load_farms.handler({})["farms"])


# --- words ------------------------------------------------------------------------

@pytest.mark.parametrize("lang", i18n.CODES)
def test_rain_and_fog_lines_exist_in_every_language(lang):
    lines = weather.lines({"rain": True, "rainMm": 12.4, "fog": True}, lang)
    assert len(lines) == 2 and "12" in lines[0] and all(line.strip() for line in lines)
    assert weather.lines({"rain": False, "fog": False}, lang) == []
    if lang != "en":
        assert lines != weather.lines({"rain": True, "rainMm": 12.4, "fog": True}, "en")


@pytest.mark.parametrize("lang", i18n.CODES)
def test_morning_wording_differs_from_the_night_wording(lang):
    night = texts.alert_text("Ayaan", "", "-1", ["x"], lang)
    day = texts.alert_text("Ayaan", "", "-1", ["x"], lang, slot="morning")
    assert night != day and night.split("\n")[0] == day.split("\n")[0]  # same "Frost warning" title
    assert i18n.t(lang, "safe_day") != i18n.t(lang, "narration_intro")


def test_hindi_advice_gets_rain_and_fog_lines_and_the_day_wording():
    farm = {**FARM, "level": "safe", "slot": "morning", "rain": True, "rainMm": 8, "fog": True}
    lines = advice.handler(farm)["textHi"]
    assert lines[0] == i18n.t("hi", "safe_day")
    assert lines[1:] == weather.lines(farm, "hi")
    severe = advice.handler({**FARM, "level": "severe", "rain": True, "rainMm": 8})["textHi"]
    assert len(severe) == 4 and severe[-1] == weather.lines({"rain": True, "rainMm": 8}, "hi")[0]


def test_hindi_voice_says_today_and_tonight_on_the_morning_run():
    farm = {**FARM, "minTempC": -1, "textHi": ["क"]}
    assert "आज और आज रात" in voice.build_narration({**farm, "slot": "morning"})
    assert "आज और आज रात" not in voice.build_narration(farm)


# --- WhatsApp -----------------------------------------------------------------------

def test_regional_alert_carries_rain_and_fog_in_text_and_voice(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "pa", monkeypatch)
    farm = {**_alert_farm(farm_id), "slot": "morning", "rain": True, "rainMm": 9.6, "fog": True}
    assert notify_whatsapp.handler(farm)["whatsapp"] == "sent"
    text = wa.sent[-2][2]
    assert text.startswith(texts.alert_text("Ramesh", i18n.where("pa", "Kullu"), "-1.5", [], "pa",
                                            slot="morning").split("\n\n")[0])
    for line in weather.lines(farm, "pa"):
        assert f"• {line}" in text and line in speech.calls[-1][1]
    assert i18n.t("pa", "narration_intro_day", name="Ramesh", where=i18n.where("pa", "Kullu"),
                  temp="-1.5") in speech.calls[-1][1]


def test_safe_note_mentions_rain_and_fog(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "te", monkeypatch)
    farm = {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7, "rain": True, "rainMm": 20, "fog": False}
    assert notify_whatsapp.handler(farm)["whatsapp"] == "sent"
    rain_line = weather.lines(farm, "te")[0]
    assert f"• {rain_line}" in wa.sent[-2][2] and rain_line in speech.calls[-1][1]


def test_calm_morning_sends_nothing_but_a_calm_evening_still_gets_its_note(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "te", monkeypatch)
    calm = {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7}
    before = len(wa.sent)
    assert notify_whatsapp.handler({**calm, "slot": "morning"})["whatsapp"] == "skipped"
    assert len(wa.sent) == before
    assert notify_whatsapp.handler({**calm, "slot": "evening"})["whatsapp"] == "sent"


def test_foggy_morning_note_uses_the_day_wording(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "ta", monkeypatch)
    farm = {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7, "slot": "morning", "fog": True}
    assert notify_whatsapp.handler(farm)["whatsapp"] == "sent"
    text = wa.sent[-2][2]
    assert text.startswith("✅ " + i18n.t("ta", "safe_day")) and i18n.t("ta", "fog_line") in text


def test_safe_text_without_rain_or_fog_is_unchanged():
    farm = {"name": "Ramesh", "village": "", "minTempC": 2.04}
    assert deliver.safe_text(farm, "hi") == deliver.safe_text({**farm, "rain": False, "fog": False}, "hi")
    assert "\n\n" not in deliver.safe_text(farm, "hi")


def test_sign_up_texts_mention_the_morning_check_too():
    for key in ("registered", "status", "restarted", "spoken_registered"):
        assert "morning" in i18n.t("en", key, crop="x", place="")
        assert "सुबह" in i18n.t("hi", key, crop="x", place="")
