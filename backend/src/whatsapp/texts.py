"""Replies the farmer sees on WhatsApp, in their language. Short and simple on purpose.

The words live in src/i18n/<language>.json (see i18n.py). The Hindi constants
below are kept for code and tests that only ever speak Hindi.
"""
from common.place import short_place
from whatsapp.i18n import t


def welcome(name, button=True, lang="hi"):
    hello = t(lang, "hello_name", name=name) if name else t(lang, "hello")
    hint = t(lang, "location_button_hint") if button else t(lang, "start_paperclip")
    return hello + t(lang, "intro") + "\n\n" + hint


def crop_not_understood(heard, lang="hi"):
    heard = (heard or "").strip()[:120]
    said = t(lang, "heard", heard=heard) if heard else ""
    return said + t(lang, "crop_not_understood")


def registered(crop_name, village, lang="hi"):
    village = short_place(village)
    place = t(lang, "registered_place", village=village) if village else ""
    return t(lang, "registered", crop=crop_name, place=place)


def status(crop_name, village, lang="hi"):
    village = short_place(village)
    place = (t(lang, "status_place", crop=crop_name, village=village) if village
             else t(lang, "status_noplace", crop=crop_name))
    return t(lang, "status", place=place)


def alert_text(name, where, temp_text, lines, lang="hi", slot=None):
    key = "alert_head_day" if slot == "morning" else "alert_head"
    head = t(lang, key, name=name, where=where, temp=temp_text)
    return "\n".join([head, "", *[f"• {line}" for line in lines]])


# Hindi, as before.
LOCATION_BUTTON_HINT = t("hi", "location_button_hint")
LOCATION_PAPERCLIP_HINT = t("hi", "location_paperclip_hint")
ASK_LOCATION_AGAIN = t("hi", "ask_location_again")
ASK_LOCATION_AGAIN_TEXT = t("hi", "ask_location_again_text")
OUTSIDE_INDIA = t("hi", "outside_india")
ASK_CROP = t("hi", "ask_crop")
ASK_CROP_TEXT = t("hi", "ask_crop_text")
ASK_OTHER_CROP = t("hi", "ask_other_crop")
LISTENING = t("hi", "listening")
VOICE_FAILED = t("hi", "voice_failed")
LOCATION_UPDATED = t("hi", "location_updated")
STOPPED = t("hi", "stopped")
RESTARTED = t("hi", "restarted")
