"""The sign-up questions, spoken as voice notes for farmers who can't read.

Each question still goes out as text as well; the voice comes first, so the
farmer can just press play. It is a spoken version of the question: shorter,
with no symbols or menu names, in the farmer's language (tts.py): Polly for
Hindi and English, Sarvam for the regional languages. If the farmer's
language can't be spoken right now, the Hindi voice note goes instead; if no
voice can be made at all it is skipped quietly, and the text still goes.

The fixed questions are uploaded to WhatsApp once per Lambda container and the
media id reused, so most prompts cost one Graph call, not speech plus an upload.
"""
import hashlib
import logging
import time

from alerts.voice import clean, village_for_speech
from common.place import short_place
from whatsapp import config, graph, i18n, tts

logger = logging.getLogger()

MEDIA_TTL_SECONDS = 24 * 3600  # WhatsApp keeps uploaded media for 30 days
KEYS = ("welcome", "ask_location", "outside_india", "ask_crop", "crop_not_understood",
        "welcome_paperclip", "ask_location_paperclip", "ask_crop_number", "ask_group_number")
# Where menus are numbered text, these questions say "press the pin button" or
# "send the number" instead of "press the button below".
NUMBERED = {"welcome": "welcome_paperclip", "ask_location": "ask_location_paperclip",
            "ask_crop": "ask_group_number"}

# Hindi, as before (tests and the language list use them).
SCRIPTS = {key: i18n.t("hi", f"spoken_{key}") for key in KEYS}


def script(key, lang="hi"):
    return i18n.t(lang, f"spoken_{key}")


def registered_script(crop_name, village, lang="hi"):
    joiner = " या " if i18n.normalize(lang) == "hi" else ", "
    crop_name = (crop_name or "").replace(" / ", joiner)  # "किन्नू / नींबू" is read as "किन्नू या नींबू"
    place = ""
    village = short_place(village)
    if village:
        spoken_village = village_for_speech(village) if i18n.normalize(lang) == "hi" else clean(village)
        place = i18n.t(lang, "spoken_place", village=spoken_village)
    return i18n.t(lang, "spoken_registered", crop=crop_name, place=place)


_media = {}  # sha256 of language + text -> (media_id, is_voice_note, uploaded_at)


def _media_id(text, lang, now):
    key = hashlib.sha256(f"{lang}\n{text}".encode("utf-8")).hexdigest()
    cached = _media.get(key)
    if cached and now - cached[2] < MEDIA_TTL_SECONDS:
        return cached[0], cached[1]
    data, mime, filename, voice = tts.synthesize(text, lang)
    media_id = graph.upload_media(data, mime, filename)
    _media[key] = (media_id, voice, now)
    return media_id, voice


def _send(wa_id, text, lang, now):
    media_id, voice = _media_id(text, lang, now)
    graph.send_audio(wa_id, media_id, voice=voice)


def say(wa_id, text, now=None, lang="hi", hindi=None):
    """Send `text` as a voice message in `lang`. If that can't be made, send
    `hindi` (the same words in Hindi) instead. Returns True if a voice went; never raises."""
    if not text:
        return False
    now = now if now is not None else time.time()
    lang = i18n.normalize(lang)
    try:
        _send(wa_id, text, lang, now)
        return True
    except Exception as exc:  # noqa: BLE001 - the text question still goes
        logger.warning("spoken question failed lang=%s (%s: %s)", lang, type(exc).__name__, exc)
    if lang == "hi" or not hindi:
        return False
    try:
        _send(wa_id, hindi, "hi", now)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Hindi voice fallback failed (%s: %s)", type(exc).__name__, exc)
        return False


def say_key(wa_id, key, lang="hi", now=None):
    """Speak one of the fixed questions in the farmer's language, Hindi if that fails."""
    if config.numbered_menus():
        key = NUMBERED.get(key, key)
    return say(wa_id, script(key, lang), now=now, lang=lang, hindi=SCRIPTS[key])
