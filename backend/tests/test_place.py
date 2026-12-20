"""Short place names: farmers read and hear "Kaza", not a map label."""
from decimal import Decimal

import pytest

from common.place import short_place
from whatsapp import texts


@pytest.mark.parametrize("raw, short", [
    ("63Hc+9Xf, Near Kaza Monastery, Kaza, Kaza Khas, Himachal Pra", "Kaza"),
    ("8J3G63HC+9XF Kaza, Himachal Pradesh", "Kaza"),
    ("Ward 3, Rampur, Shimla, Himachal Pradesh 172001", "Rampur"),
    ("Kullu, Himachal Pradesh", "Kullu"),
    ("Moga", "Moga"),
    ("  मोगा  ", "मोगा"),
    ("Sector 17", "Sector 17"),          # nothing better to keep
    ("63HC+9XF", ""),
    ("", ""),
    (None, ""),
    ("A" * 80, "A" * 30),
])
def test_short_place(raw, short):
    assert short_place(raw) == short


def test_farmer_texts_use_the_short_name():
    long = "63Hc+9Xf, Near Kaza Monastery, Kaza, Kaza Khas, Himachal Pra"
    assert texts.status("Potato", long, "en") == texts.status("Potato", "Kaza", "en")
    assert texts.registered("Potato", long, "en") == texts.registered("Potato", "Kaza", "en")


def test_alerts_and_dashboard_shorten_farms_saved_with_a_long_label(monkeypatch):
    from alerts import load_farms
    from farms import list_farms

    item = {"farmId": "k", "name": "Ayaan", "crop": "potato", "lat": Decimal("32.2281"),
            "lon": Decimal("78.0723"),
            "village": "63Hc+9Xf, Near Kaza Monastery, Kaza, Kaza Khas, Himachal Pra"}

    class Table:
        def get_item(self, Key):  # noqa: N803
            return {"Item": item}

        def scan(self, **_):
            return {"Items": [item]}

    monkeypatch.setattr(load_farms, "farms_table", lambda: Table())
    monkeypatch.setattr(list_farms, "farms_table", lambda: Table())
    assert load_farms.handler({"farmId": "k"})["farms"][0]["village"] == "Kaza"
    assert list_farms.to_response_item(item)["village"] == "Kaza"


LONG = "63Hc+9Xf, Near Kaza Monastery, Kaza, Kaza Khas, Himachal Pra"


def test_voice_notes_say_the_short_name_in_every_language():
    from alerts.voice import build_narration
    from whatsapp import deliver, i18n, spoken

    farm = {"farmId": "k", "name": "Ayaan", "village": LONG, "crop": "potato", "minTempC": -1.1,
            "level": "severe", "textHi": ["एक", "दो", "तीन"], "slot": "evening"}
    hindi = build_narration(farm)
    assert "Kaza" in hindi and "63H" not in hindi and "Monastery" not in hindi
    for lang in i18n.CODES:
        text = deliver.narration(farm, lang, ["x"])
        assert "63H" not in text and "Monastery" not in text, lang
        assert "Kaza" in text or "काज़ा" in text, lang
        signup = spoken.registered_script("Potato", LONG, lang)
        assert "63H" not in signup and "Monastery" not in signup, lang
