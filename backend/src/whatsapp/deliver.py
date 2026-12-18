"""Send one frost alert to a farmer on WhatsApp.

Inside the 24-hour window: the Hindi lines as text, then Kajal's voice note
(Polly OGG/Opus, sent as a WhatsApp voice message). If that voice fails, the
MP3 the pipeline already saved is sent as an audio file instead.
Outside the window: a Meta-approved template if one is configured, else nothing.
Returns "sent", "sent_text_only", "template" or "outside_window".
"""
import logging
import os

import boto3

from alerts.voice import ENGINE, LANGUAGE_CODE, VOICE_ID, build_narration, village_for_speech
from whatsapp import config, graph, texts, users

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


def speak(text):
    """Kajal reading Hindi text, as OGG/Opus (what WhatsApp needs for a voice note)."""
    response = _polly_client().synthesize_speech(
        Engine=ENGINE, VoiceId=VOICE_ID, LanguageCode=LANGUAGE_CODE,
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


def send_alert(wa_id, farm, audio_key, user, now=None):
    name = (farm.get("name") or "किसान").strip()
    place = village_for_speech(farm.get("village"))
    if users.in_window(user, now=now):
        graph.send_text(wa_id, texts.alert_text(name, place, temp_text(farm["minTempC"]), farm["textHi"]))
        return "sent" if _send_voice(wa_id, farm, audio_key) else "sent_text_only"
    template = config.alert_template()
    if template:
        graph.send_template(wa_id, template, config.template_language(),
                            [name, place, temp_text(farm["minTempC"])])
        return "template"
    return "outside_window"
