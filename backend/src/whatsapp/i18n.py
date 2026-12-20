"""The farmer's language: every WhatsApp question, button, alert and advice line.

The words come from fixed translation files (src/i18n/<code>.json), one per
language, never from machine translation at send time. hi.json holds the
original Hindi; the others follow its keys exactly (tests check this). A
string missing from a language falls back to Hindi, so a gap never breaks
sign-up. A native speaker should review each file before it reaches farmers
(see README).

The farmer picks a language once, by tapping it in a list where each name is
written in its own script, and it is stored on their WhatsAppUsers item.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

from common.place import short_place

FILES = Path(__file__).resolve().parent.parent / "i18n"
DEFAULT = "hi"
CHOICE_PREFIX = "lang:"

# (code, name in its own script, English name). A WhatsApp list holds at most
# 10 rows, so these are Hindi, English and the eight most spoken regional
# languages among India's farmers.
LANGUAGES = [
    ("hi", "हिन्दी", "Hindi"),
    ("en", "English", "English"),
    ("bn", "বাংলা", "Bengali"),
    ("mr", "मराठी", "Marathi"),
    ("te", "తెలుగు", "Telugu"),
    ("ta", "தமிழ்", "Tamil"),
    ("gu", "ગુજરાતી", "Gujarati"),
    ("kn", "ಕನ್ನಡ", "Kannada"),
    ("pa", "ਪੰਜਾਬੀ", "Punjabi"),
    ("or", "ଓଡ଼ିଆ", "Odia"),
]
CODES = [code for code, _, _ in LANGUAGES]

# The language list itself is read before a language is known, so it speaks both.
LIST_BODY = "अपनी भाषा चुनिए। नीचे का बटन दबाइए।\nChoose your language. Press the button below."
LIST_BUTTON = "भाषा / Language"
LIST_SECTION = "भाषा / Language"
SPOKEN_CHOOSE = "अपनी भाषा चुनने के लिए नीचे का बटन दबाइए, फिर अपनी भाषा का नाम दबाइए।"
# The same, where menus are numbered text (Twilio's sandbox has no lists).
LIST_BODY_NUMBER = "अपनी भाषा का नंबर भेजिए।\nSend the number of your language."
SPOKEN_CHOOSE_NUMBER = "अपनी भाषा चुनने के लिए उसका नंबर भेजिए। हिंदी के लिए एक भेजिए।"
LIST_WRONG_NUMBER = "यह नंबर सूची में नहीं है। 1 से 10 तक का नंबर भेजिए।\nThat number is not on the list. Send a number from 1 to 10."

# Typing one of these at any time brings the language list back.
LANGUAGE_WORDS = {
    "language", "lang", "bhasha", "bhasa", "bhaasha",
    "भाषा", "ভাষা", "భాష", "மொழி", "ભાષા", "ಭಾಷೆ", "ਭਾਸ਼ਾ", "ଭାଷା",
}

_PLACEHOLDER = re.compile(r"\{(\w+)\}")


@lru_cache(maxsize=None)
def _load(lang):
    return json.loads((FILES / f"{lang}.json").read_text(encoding="utf-8"))


def normalize(lang):
    lang = str(lang or "").strip().lower()
    return lang if lang in CODES else DEFAULT


def lang_of(user):
    """The language stored for this farmer, or Hindi."""
    return normalize((user or {}).get("lang"))


def _get(lang, part, key):
    lang = normalize(lang)
    value = _load(lang)[part].get(key)
    if value is None and lang != DEFAULT:
        value = _load(DEFAULT)[part].get(key)
    return value


def t(lang, key, **values):
    """A UI string in the farmer's language, with {placeholders} filled in."""
    text = _get(lang, "ui", key)
    if text is None:
        raise KeyError(key)
    return text.format(**values) if values else text


def crop_name(lang, crop):
    crop = str(crop or "").strip().lower()
    return _get(lang, "crops", crop) or crop


def advice(lang, key, **values):
    text = _get(lang, "advice", key)
    if text is None:
        raise KeyError(key)
    return text.format(**values) if values else text


def placeholders(text):
    return set(_PLACEHOLDER.findall(text))


def choice_id(lang):
    return CHOICE_PREFIX + lang


def lang_from_choice(choice):
    """'lang:ta' -> 'ta'; anything else -> None."""
    choice = str(choice or "")
    if not choice.startswith(CHOICE_PREFIX):
        return None
    code = choice[len(CHOICE_PREFIX):]
    return code if code in CODES else None


def list_rows():
    """One list row per language: its own name, with the English name under it."""
    return [(choice_id(code), own, english) for code, own, english in LANGUAGES]


def where(lang, village):
    """'Moga में' / 'in Moga'; 'in your area' when there is no village name."""
    from alerts.voice import VILLAGE_HI, clean  # noqa: PLC0415 - avoids an import cycle

    name = clean(short_place(village))
    if not name:
        return t(lang, "in_your_area")
    if normalize(lang) == "hi":
        name = VILLAGE_HI.get(name.lower(), name)
    return t(lang, "in_place", place=name)


def file_codes():
    """Languages that have a translation file on disk."""
    return sorted(p.stem for p in FILES.glob("*.json"))
