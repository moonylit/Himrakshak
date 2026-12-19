"""Text to speech in regional languages through Bhashini (Government of India).

Amazon Polly speaks Hindi and Indian English only, so the other languages are
spoken by Bhashini's TTS. Its API works in two calls, as its docs describe
(https://bhashini.gitbook.io/bhashini-apis):

1. Pipeline config: POST to the ULCA endpoint with the user's userID and
   ulcaApiKey. It answers which languages the pipeline speaks, the serviceId
   for each, and an inference endpoint with its own key.
2. Pipeline compute: POST the text to that endpoint. The answer carries the
   audio as base64 WAV.

The two credentials live in SSM Parameter Store as SecureString parameters,
never in Git or in the template:

    {prefix}/user-id   the User ID shown on the Bhashini profile page
    {prefix}/api-key   an API key generated on that page

The prefix defaults to /himrakshak/bhashini. The config answer is cached for
an hour per language. Any failure (no key, a language the pipeline doesn't
list, a timeout) raises BhashiniError; callers then fall back to the Hindi
voice note, so a farmer always gets the text and some voice.
"""
import base64
import json
import logging
import os
import time
import urllib.error
import urllib.request

logger = logging.getLogger()

DEFAULT_PREFIX = "/himrakshak/bhashini"
CONFIG_URL = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
PIPELINE_ID = "64392f96daac500b55c543cd"  # MeitY's pipeline, as named in Bhashini's docs
SECRET_CACHE_SECONDS = 300
CONFIG_CACHE_SECONDS = 3600
DOWN_SECONDS = 300          # after a failure, don't keep a farmer waiting on retries
CONFIG_TIMEOUT = 5
COMPUTE_TIMEOUT = 8

_ssm = None
_secrets = {"at": 0.0, "values": {}}
_configs = {}               # lang -> (at, service_id, callback_url, auth_name, auth_value, gender)
_down_until = {"at": 0.0}


class BhashiniError(Exception):
    pass


def _ssm_client():
    global _ssm
    if _ssm is None:
        import boto3  # noqa: PLC0415

        _ssm = boto3.client("ssm")
    return _ssm


def _prefix():
    return (os.environ.get("BHASHINI_SSM_PREFIX", "").strip() or DEFAULT_PREFIX).rstrip("/")


def _credentials():
    now = time.monotonic()
    if _secrets["values"] and now - _secrets["at"] < SECRET_CACHE_SECONDS:
        return _secrets["values"]
    values = {}
    try:
        result = _ssm_client().get_parameters(
            Names=[f"{_prefix()}/user-id", f"{_prefix()}/api-key"], WithDecryption=True)
        for param in result.get("Parameters", []):
            values[param["Name"].rsplit("/", 1)[-1]] = param["Value"].strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not read Bhashini credentials (%s)", type(exc).__name__)
    _secrets.update(at=now, values=values)
    return values


def configured():
    creds = _credentials()
    return bool(creds.get("user-id") and creds.get("api-key"))


def _post(url, headers, body, timeout):
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST",
                                     headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https URLs
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise BhashiniError(f"HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise BhashiniError(type(exc).__name__) from None


def _pick_voice(config):
    voices = [str(v).lower() for v in config.get("supportedVoices") or []]
    if not voices or "female" in voices:
        return "female"
    return voices[0]


def _config(lang):
    cached = _configs.get(lang)
    if cached and time.monotonic() - cached[0] < CONFIG_CACHE_SECONDS:
        return cached
    creds = _credentials()
    if not (creds.get("user-id") and creds.get("api-key")):
        raise BhashiniError("not configured")
    answer = _post(CONFIG_URL, {"userID": creds["user-id"], "ulcaApiKey": creds["api-key"]}, {
        "pipelineTasks": [{"taskType": "tts", "config": {"language": {"sourceLanguage": lang}}}],
        "pipelineRequestConfig": {"pipelineId": PIPELINE_ID},
    }, CONFIG_TIMEOUT)
    service = None
    for task in answer.get("pipelineResponseConfig") or []:
        for config in task.get("config") or []:
            if (config.get("language") or {}).get("sourceLanguage") == lang and config.get("serviceId"):
                service = config
                break
        if service:
            break
    endpoint = answer.get("pipelineInferenceAPIEndPoint") or {}
    key = endpoint.get("inferenceApiKey") or {}
    if not service or not endpoint.get("callbackUrl") or not key.get("value"):
        raise BhashiniError(f"no TTS for {lang}")
    if not str(endpoint["callbackUrl"]).startswith("https://"):
        raise BhashiniError("inference endpoint is not https")
    entry = (time.monotonic(), service["serviceId"], endpoint["callbackUrl"],
             key.get("name") or "Authorization", key["value"], _pick_voice(service))
    _configs[lang] = entry
    return entry


def tts(text, lang):
    """WAV bytes of `text` spoken in `lang` (e.g. 'ta'). Raises BhashiniError."""
    if time.monotonic() < _down_until["at"]:
        raise BhashiniError("recently failed")
    try:
        _, service_id, url, auth_name, auth_value, gender = _config(lang)
        answer = _post(url, {auth_name: auth_value}, {
            "pipelineTasks": [{"taskType": "tts", "config": {
                "language": {"sourceLanguage": lang}, "serviceId": service_id, "gender": gender}}],
            "inputData": {"input": [{"source": text}], "audio": [{"audioContent": None}]},
        }, COMPUTE_TIMEOUT)
        audio = ((answer.get("pipelineResponse") or [{}])[0].get("audio") or [{}])[0].get("audioContent")
        if not audio:
            raise BhashiniError("no audio in answer")
        return base64.b64decode(audio)
    except BhashiniError as exc:
        if str(exc) != "not configured":
            _down_until["at"] = time.monotonic() + DOWN_SECONDS
        raise
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        _down_until["at"] = time.monotonic() + DOWN_SECONDS
        raise BhashiniError(type(exc).__name__) from None


def reset():
    """For tests."""
    _secrets.update(at=0.0, values={})
    _configs.clear()
    _down_until["at"] = 0.0
