"""The sign-up questions, spoken as Hindi voice notes for farmers who can't read.

Each question still goes out as text as well; the voice note comes first, so the
farmer can just press play. Kajal (Polly, OGG/Opus) reads a spoken version of
the question: shorter, with no symbols or menu names. A voice note that can't be
made is skipped quietly, and the text still goes.

The fixed questions are uploaded to WhatsApp once per Lambda container and the
media id reused, so most prompts cost one Graph call, not Polly plus an upload.
"""
import hashlib
import logging
import time

from alerts.voice import village_for_speech
from whatsapp import deliver, graph

logger = logging.getLogger()

MEDIA_TTL_SECONDS = 24 * 3600  # WhatsApp keeps uploaded media for 30 days

SCRIPTS = {
    "welcome": ("नमस्ते! मैं हिमरक्षक हूँ। पाला पड़ने से पहले मैं आपको आवाज़ में सलाह भेजूँगा। "
                "शुरू करने के लिए खेत पर खड़े होकर नीचे का बटन दबाइए, लोकेशन अपने-आप आ जाएगी।"),
    "ask_location": "पहले अपने खेत की लोकेशन भेजिए। नीचे का बटन दबाइए।",
    "outside_india": "यह लोकेशन भारत के बाहर लगती है। अपने खेत की सही लोकेशन भेजिए।",
    "ask_crop": "लोकेशन मिल गई। अब नीचे अपनी फ़सल की तस्वीर देखकर उसका बटन दबाइए।",
    "crop_not_understood": "माफ़ कीजिए, फ़सल का नाम समझ नहीं आया। एक बार फिर बताइए।",
}


def registered_script(crop_hi, village):
    crop_hi = (crop_hi or "").replace(" / ", " या ")  # "किन्नू / नींबू" is read as "किन्नू या नींबू"
    place = f", गाँव {village_for_speech(village)}" if (village or "").strip() else ""
    return (f"धन्यवाद! आपका खेत जुड़ गया। फ़सल {crop_hi}{place}। "
            "हर शाम छह बजे हम मौसम देखेंगे। पाले का खतरा हुआ, तो आपको आवाज़ में सलाह भेजेंगे।")


_media = {}  # sha256 of the spoken text -> (media_id, uploaded_at)


def _media_id(text, now):
    key = hashlib.sha256(text.encode("utf-8")).hexdigest()
    cached = _media.get(key)
    if cached and now - cached[1] < MEDIA_TTL_SECONDS:
        return cached[0]
    media_id = graph.upload_media(deliver.speak(text), "audio/ogg", "himrakshak-question.ogg")
    _media[key] = (media_id, now)
    return media_id


def say(wa_id, text, now=None):
    """Send `text` as a voice note. Returns True if it went; never raises."""
    if not text:
        return False
    try:
        graph.send_audio(wa_id, _media_id(text, now if now is not None else time.time()), voice=True)
        return True
    except Exception as exc:  # noqa: BLE001 - the text question still goes
        logger.warning("spoken question failed (%s: %s)", type(exc).__name__, exc)
        return False
