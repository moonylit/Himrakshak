"""Step: turn the Hindi lines into an MP3 voice note (Polly, neural, Kajal).

Safe farms get no audio. The MP3 is stored privately in S3 at
audio/{farmId}/{date}.mp3; playback happens through presigned URLs.
"""
import logging
import os
import re

import boto3

from common.place import short_place

logger = logging.getLogger()
logger.setLevel(logging.INFO)

VOICE_ID = "Kajal"
LANGUAGE_CODE = "hi-IN"
ENGINE = "neural"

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


# --- pronunciation helpers -------------------------------------------------

_NUMBERS_HI = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस "
    "ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
    "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस "
    "इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस "
    "इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास"
).split()
_DIGITS_HI = _NUMBERS_HI[:10]

# Demo villages typed in Latin letters get a Devanagari spelling so the Hindi
# voice reads them naturally. Anything else is passed through unchanged.
VILLAGE_HI = {
    "moga": "मोगा",
    "mandi": "मंडी",
    "hisar": "हिसार",
    "meerut": "मेरठ",
    "sikar": "सीकर",
    "kullu": "कुल्लू",
}


def temperature_to_hindi(temp_c):
    """-1.5 -> 'माइनस एक दशमलव पाँच'; 1 -> 'एक'. Falls back to digits if > 50."""
    value = round(float(temp_c), 1)
    sign = "माइनस " if value < 0 else ""
    value = abs(value)
    whole = int(value)
    tenth = int(round((value - whole) * 10))
    if whole >= len(_NUMBERS_HI):
        return f"{'-' if sign else ''}{value:g}"
    words = _NUMBERS_HI[whole]
    if tenth:
        words += f" दशमलव {_DIGITS_HI[tenth]}"
    return sign + words


def _clean(text, limit=60):
    text = re.sub(r"[\x00-\x1f\x7f<>&]", " ", str(text or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


clean = _clean  # public name, used by whatsapp.i18n


def village_for_speech(village):
    cleaned = _clean(short_place(village))
    if not cleaned:
        return "आपके इलाके"  # "in your area": WhatsApp farms may have no village name
    return VILLAGE_HI.get(cleaned.lower(), cleaned)


def build_narration(farm):
    when = "आज और आज रात" if farm.get("slot") == "morning" else "आज रात"
    intro = (
        f"नमस्ते {_clean(farm.get('name'))} जी।\n"
        f"{when} {village_for_speech(farm.get('village'))} में तापमान "
        f"{temperature_to_hindi(farm['minTempC'])} डिग्री तक गिर सकता है।"
    )
    return "\n".join([intro, *farm["textHi"]])


def audio_key(farm_id, date):
    return f"audio/{farm_id}/{date}.mp3"


def handler(event, context=None):
    farm = event
    if farm["level"] == "safe":
        return {**farm, "audioKey": ""}

    response = _polly_client().synthesize_speech(
        Engine=ENGINE,
        VoiceId=VOICE_ID,
        LanguageCode=LANGUAGE_CODE,
        OutputFormat="mp3",
        Text=build_narration(farm),
    )
    key = audio_key(farm["farmId"], farm["date"])
    _s3_client().put_object(
        Bucket=os.environ["AUDIO_BUCKET"],
        Key=key,
        Body=response["AudioStream"].read(),
        ContentType="audio/mpeg",
    )
    logger.info("voice farmId=%s key=%s", farm["farmId"], key)
    return {**farm, "audioKey": key}
