"""Text to speech in regional languages through Sarvam AI's Bulbul.

Amazon Polly speaks Hindi and Indian English only, so Bengali, Marathi,
Telugu, Tamil, Gujarati, Kannada, Punjabi and Odia are spoken by Sarvam's
Bulbul text-to-speech REST API (https://docs.sarvam.ai):

    POST https://api.sarvam.ai/text-to-speech
    header  api-subscription-key: <key>
    body    {"text", "language_code" (e.g. "ta-IN"; Odia is "od-IN"),
             "model", "speaker", "output_audio_codec", ...}
    answer  {"request_id", "audios": [<base64 audio>]}

We ask for MP3, which WhatsApp accepts as an audio message, so no converting
is needed. The key lives in SSM Parameter Store as a SecureString, never in
Git or in the template:

    {prefix}/api-key   a key from the Sarvam dashboard (indus.sarvam.ai)

The prefix defaults to /himrakshak/sarvam. Any failure (no key, an error
answer, a timeout) raises SarvamError; callers then send the Hindi voice note,
so a farmer always gets the text and some voice.
"""
import base64
import json
import logging
import os
import time
import urllib.error
import urllib.request

logger = logging.getLogger()

DEFAULT_PREFIX = "/himrakshak/sarvam"
URL = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v3"     # covers all 11 of Sarvam's languages, Odia included
SPEAKER = "ishita"      # a female bulbul:v3 voice that Sarvam demonstrates in every language
MAX_CHARS = 2500        # Sarvam's limit per request
SECRET_CACHE_SECONDS = 300
DOWN_SECONDS = 300      # after a failure, don't keep a farmer waiting on retries
TIMEOUT = 10

# Our language codes -> Sarvam's. Odia is "od-IN" there, not "or-IN".
LANGUAGE_CODES = {
    "bn": "bn-IN", "mr": "mr-IN", "te": "te-IN", "ta": "ta-IN", "gu": "gu-IN",
    "kn": "kn-IN", "pa": "pa-IN", "or": "od-IN", "hi": "hi-IN", "en": "en-IN",
}

_ssm = None
_secrets = {"at": 0.0, "key": ""}
_down_until = {"at": 0.0}


class SarvamError(Exception):
    pass


def _ssm_client():
    global _ssm
    if _ssm is None:
        import boto3  # noqa: PLC0415

        _ssm = boto3.client("ssm")
    return _ssm


def _prefix():
    return (os.environ.get("SARVAM_SSM_PREFIX", "").strip() or DEFAULT_PREFIX).rstrip("/")


def _api_key():
    now = time.monotonic()
    if _secrets["key"] and now - _secrets["at"] < SECRET_CACHE_SECONDS:
        return _secrets["key"]
    key = ""
    try:
        result = _ssm_client().get_parameters(Names=[f"{_prefix()}/api-key"], WithDecryption=True)
        params = result.get("Parameters", [])
        key = params[0]["Value"].strip() if params else ""
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not read the Sarvam key (%s)", type(exc).__name__)
    _secrets.update(at=now, key=key)
    return key


def configured():
    return bool(_api_key())


def _post(body, key):
    request = urllib.request.Request(
        URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "api-subscription-key": key})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - fixed https URL
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SarvamError(f"HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise SarvamError(type(exc).__name__) from None


def tts(text, lang):
    """MP3 bytes of `text` spoken in `lang` (our code, e.g. 'ta'). Raises SarvamError."""
    code = LANGUAGE_CODES.get(lang)
    if not code:
        raise SarvamError(f"no Sarvam voice for {lang}")
    if time.monotonic() < _down_until["at"]:
        raise SarvamError("recently failed")
    key = _api_key()
    if not key:
        raise SarvamError("not configured")
    try:
        answer = _post({
            "text": text[:MAX_CHARS], "language_code": code, "model": MODEL, "speaker": SPEAKER,
            "output_audio_codec": "mp3", "speech_sample_rate": 22050, "enable_preprocessing": True,
        }, key)
        audios = answer.get("audios") or []
        if not audios or not audios[0]:
            raise SarvamError("no audio in answer")
        return base64.b64decode(audios[0])
    except SarvamError:
        _down_until["at"] = time.monotonic() + DOWN_SECONDS
        raise
    except (ValueError, TypeError, AttributeError) as exc:
        _down_until["at"] = time.monotonic() + DOWN_SECONDS
        raise SarvamError(type(exc).__name__) from None


def reset():
    """For tests."""
    _secrets.update(at=0.0, key="")
    _down_until["at"] = 0.0
