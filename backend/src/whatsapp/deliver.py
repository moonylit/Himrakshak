"""Send one frost alert to a farmer on WhatsApp, in their language.

Inside the 24-hour window: the advice lines as text, then a voice message.
Hindi farmers get Kajal's voice note (Polly OGG/Opus). Farmers who chose
another language get the text from the translation files and a voice message
in that language (tts.py); if that voice can't be made they get the Hindi voice
note. If the Hindi voice note fails too, the MP3 the pipeline already saved is
sent as an audio file instead.
Outside the window: a Meta-approved template if one is configured, else nothing.
Returns "sent", "sent_text_only", "template" or "outside_window".

On a safe night the farmer gets a short note instead (send_safe): no frost
tonight and the forecast low, as text and a voice message in their language,
built from lines the translation files already hold. It is never sent as the
frost template, so outside the 24-hour window nothing goes.
"""
import logging
import os

import boto3

from alerts import crop_advice
from alerts.voice import ENGINE, LANGUAGE_CODE, VOICE_ID, build_narration, clean, village_for_speech
from whatsapp import config, graph, i18n, texts, users

logger = logging.getLogger()

_polly = None
_s3 = None


def _polly_client():
    global _polly
    if _polly is None:
        _polly = boto3.client("polly")
    return _polly


def _s3_client():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def temp_text(min_temp_c):
    value = round(float(min_temp_c), 1)
    return f"{value:g}"


def speak(text, language_code=LANGUAGE_CODE):
    """Kajal reading Hindi (or Indian English) text, as OGG/Opus (what WhatsApp needs for a voice note)."""
    response = _polly_client().synthesize_speech(
        Engine=ENGINE, VoiceId=VOICE_ID, LanguageCode=language_code,
        OutputFormat="ogg_opus", SampleRate="48000", Text=text,
    )
    return response["AudioStream"].read()


def _voice_note(farm):
    return speak(build_narration(farm))


def _send_voice(wa_id, farm, audio_key):
    try:
        media_id = graph.upload_media(_voice_note(farm), "audio/ogg", "himrakshak-alert.ogg")
        graph.send_audio(wa_id, media_id, voice=True)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("voice note failed (%s: %s); trying the saved MP3", type(exc).__name__, exc)
    if not audio_key:
        return False
    try:
        mp3 = _s3_client().get_object(Bucket=os.environ["AUDIO_BUCKET"], Key=audio_key)["Body"].read()
        media_id = graph.upload_media(mp3, "audio/mpeg", "himrakshak-alert.mp3")
        graph.send_audio(wa_id, media_id, voice=False)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("MP3 fallback failed (%s: %s)", type(exc).__name__, exc)
        return False


def advice_lines(farm, lang):
    """The alert's advice lines in the farmer's language. Hindi keeps the lines the
    pipeline chose; other languages use the same advisory lines from the
    translation files, or the standard lines when the crop has no advisory."""
    if i18n.normalize(lang) == "hi":
        return list(farm["textHi"])
    return (crop_advice.lines_for(farm.get("crop"), farm.get("level"), lang)
            or crop_advice.fallback_lines(farm.get("level") or "risk", lang))


def narration(farm, lang, lines):
    if i18n.normalize(lang) == "hi":
        return build_narration(farm)
    name = clean(farm.get("name")) or i18n.t(lang, "farmer")
    intro = i18n.t(lang, "narration_intro", name=name, where=i18n.where(lang, farm.get("village")),
                   temp=temp_text(farm["minTempC"]))
    return "\n".join([intro, *lines])


def _send_voice_in(wa_id, farm, lang, lines):
    """A voice message in the farmer's own language. True if it went."""
    from whatsapp import tts  # noqa: PLC0415 - tts imports this module

    try:
        data, mime, filename, voice = tts.synthesize(narration(farm, lang, lines), lang)
        graph.send_audio(wa_id, graph.upload_media(data, mime, filename), voice=voice)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("voice in %s failed (%s: %s); sending the Hindi one", lang, type(exc).__name__, exc)
        return False


def send_alert(wa_id, farm, audio_key, user, now=None):
    lang = i18n.lang_of(user)
    if users.in_window(user, now=now):
        if lang == "hi":
            name = (farm.get("name") or "किसान").strip()
            where = i18n.where("hi", farm.get("village"))
        else:
            name = clean(farm.get("name")) or i18n.t(lang, "farmer")
            where = i18n.where(lang, farm.get("village"))
        lines = advice_lines(farm, lang)
        graph.send_text(wa_id, texts.alert_text(name, where, temp_text(farm["minTempC"]), lines, lang))
        if lang != "hi" and _send_voice_in(wa_id, farm, lang, lines):
            return "sent"
        return "sent" if _send_voice(wa_id, farm, audio_key) else "sent_text_only"
    template = config.alert_template()
    if template:
        name = (farm.get("name") or "किसान").strip()
        graph.send_template(wa_id, template, config.template_language(),
                            [name, village_for_speech(farm.get("village")), temp_text(farm["minTempC"])])
        return "template"
    return "outside_window"


def _safe_parts(farm, lang):
    """(name, place, temp, no-frost line) for a safe-night note in `lang`."""
    name = clean(farm.get("name")) or i18n.t(lang, "farmer")
    return (name, i18n.where(lang, farm.get("village")), temp_text(farm["minTempC"]),
            crop_advice.fallback_lines("safe", lang)[0])


def safe_text(farm, lang):
    name, where, temp, line = _safe_parts(farm, lang)
    return f"✅ {line}\n" + i18n.t(lang, "narration_intro", name=name, where=where, temp=temp)


def safe_narration(farm, lang):
    name, where, temp, line = _safe_parts(farm, lang)
    return "\n".join([i18n.t(lang, "narration_intro", name=name, where=where, temp=temp), line])


def _send_safe_voice(wa_id, farm, lang):
    """The safe-night note spoken in the farmer's language, in Hindi if that can't
    be made. True if a voice went."""
    from whatsapp import tts  # noqa: PLC0415 - tts imports this module

    for spoken_lang in dict.fromkeys([lang, "hi"]):
        try:
            data, mime, filename, voice = tts.synthesize(safe_narration(farm, spoken_lang), spoken_lang)
            graph.send_audio(wa_id, graph.upload_media(data, mime, filename), voice=voice)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("safe-night voice in %s failed (%s: %s)", spoken_lang, type(exc).__name__, exc)
    return False


def send_safe(wa_id, farm, user, now=None):
    """Tell the farmer tonight is safe, with the forecast low. Returns "sent",
    "sent_text_only" or "outside_window"."""
    if not users.in_window(user, now=now):
        return "outside_window"
    lang = i18n.lang_of(user)
    graph.send_text(wa_id, safe_text(farm, lang))
    return "sent" if _send_safe_voice(wa_id, farm, lang) else "sent_text_only"
