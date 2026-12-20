"""The farmer's WhatsApp conversation.

0. Any first message      -> a list of 10 languages, each written in its own script
                             (i18n.py); a tap stores the farmer's language
1. Language tap           -> welcome, with WhatsApp's one-tap "Send location" button
2. Location pin           -> saved, crop picture buttons and a list of more crops
                             (pictures.py); its "fruit and more" row opens a second list
3. Tap on a crop picture  -> farm saved in Farms; the evening run now covers it
   or list row
   (or a typed crop name, or a voice note: Amazon Transcribe (hi-IN), then transcribed.py)
4. Later messages         -> today's alert again if there is one (this reopens
                             WhatsApp's 24-hour window), else a status line
STOP / START turn alerts off and on. Typing "language" (or भाषा, ভাষা, ...)
brings the language list back at any time.
Every message is in the farmer's language, and every sign-up question also
comes as a voice message first (spoken.py), in Hindi if their own language
can't be spoken right now. Someone who skips the language list gets Hindi.
"""
import logging
import os
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from common.db import alerts_table, farms_table, to_plain
from farms.validation import LAT_RANGE, LON_RANGE
from whatsapp import config, crops, deliver, graph, i18n, menus, pictures, spoken, texts, users

logger = logging.getLogger()
logger.setLevel(logging.INFO)

IST = timezone(timedelta(hours=5, minutes=30))
STOP_WORDS = {"stop", "बंद", "रोको", "unsubscribe"}
START_WORDS = {"start", "चालू", "शुरू"}
MEDIA_FORMATS = {  # WhatsApp mime type -> Amazon Transcribe MediaFormat
    "audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "mp4",
    "audio/aac": None, "audio/amr": "amr", "audio/webm": "webm",
}

_s3 = None
_transcribe = None


def _s3_client():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def _transcribe_client():
    global _transcribe
    if _transcribe is None:
        _transcribe = boto3.client("transcribe")
    return _transcribe


def reply(wa_id, text):
    try:
        graph.send_text(wa_id, text)
    except graph.GraphError as exc:
        logger.warning("reply to farmer failed: %s", exc)


def ask_location(wa_id, body, fallback_text, script="ask_location", lang="hi"):
    """Ask for the farm's location: a voice note, then WhatsApp's one-tap
    button (plain text if the button fails, or where there is no button)."""
    spoken.say_key(wa_id, script, lang)
    if config.numbered_menus():
        reply(wa_id, fallback_text)
        return
    try:
        graph.send_location_request(wa_id, body)
    except graph.GraphError as exc:
        logger.warning("location button failed (%s); asking in text", exc)
        reply(wa_id, fallback_text)


def send_language_list(wa_id):
    """The 10 languages as one WhatsApp list, each in its own script. True if it went."""
    numbered = config.numbered_menus()
    spoken.say(wa_id, i18n.SPOKEN_CHOOSE_NUMBER if numbered else i18n.SPOKEN_CHOOSE)
    try:
        graph.send_list(wa_id, i18n.LIST_BODY_NUMBER if numbered else i18n.LIST_BODY, i18n.LIST_BUTTON,
                        [(i18n.LIST_SECTION, i18n.list_rows())])
        users.update(wa_id, menu=menus.LANGUAGE)
        return True
    except graph.GraphError as exc:
        logger.warning("language list failed (%s); going on in Hindi", exc)
        return False


def welcome(user, lang):
    wa_id, name = user["waId"], user.get("name", "")
    ask_location(wa_id, texts.welcome(name, lang=lang), texts.welcome(name, button=False, lang=lang),
                 "welcome", lang)
    users.update(wa_id, welcomed=True)
    return "asked_location"


def set_language(user, lang):
    wa_id = user["waId"]
    users.update(wa_id, lang=lang, langAsked=True, menu="")
    step = user.get("step") or "awaiting_location"
    if step == "awaiting_location":
        welcome(user, lang)
    else:
        reply(wa_id, i18n.t(lang, "language_changed"))
        if step == "awaiting_crop":
            ask_crop(wa_id, lang)
    logger.info("language set lang=%s step=%s", lang, step)
    return "language_set"


# --- entry point ---------------------------------------------------------------

def handle(msg, now=None):
    """Handle one parsed incoming message. Returns a short outcome for logs/tests."""
    wa_id = msg["from"]
    user, duplicate = users.touch(wa_id, msg.get("name", ""), msg["id"], now=now)
    if duplicate:
        return "duplicate"

    kind = msg.get("type")
    word = (msg.get("text") or "").strip().lower()
    lang = i18n.lang_of(user)

    if word in STOP_WORDS:
        users.update(wa_id, optedOut=True)
        reply(wa_id, i18n.t(lang, "stopped"))
        return "stopped"
    if word in START_WORDS:
        users.update(wa_id, optedOut=False)
        if user.get("step") == "registered":
            reply(wa_id, i18n.t(lang, "restarted"))
            return "restarted"

    if config.numbered_menus() and kind == "text" and user.get("menu"):
        choice = menus.choice_for(msg.get("text"), user["menu"])
        if choice:  # "5" after a numbered menu counts as tapping its 5th row
            msg = {**msg, "type": "interactive", "choice": choice}
            kind = "interactive"
        elif menus.is_number(msg.get("text")):  # a number that isn't on the list
            if user["menu"] == menus.LANGUAGE and not user.get("lang"):
                reply(wa_id, i18n.LIST_WRONG_NUMBER)
            else:
                reply(wa_id, i18n.t(lang, "wrong_number"))
            return "wrong_number"

    chosen_lang = i18n.lang_from_choice(msg.get("choice")) if kind == "interactive" else None
    if chosen_lang:
        return set_language(user, chosen_lang)
    if word in i18n.LANGUAGE_WORDS and kind == "text":
        users.update(wa_id, langAsked=True)
        if send_language_list(wa_id):
            return "asked_language"

    step = user.get("step") or "awaiting_location"
    if kind == "location":
        return handle_location(user, msg["location"])
    if step == "awaiting_location":
        if user.get("welcomed"):
            ask_location(wa_id, i18n.t(lang, "ask_location_again"), i18n.t(lang, "ask_location_again_text"),
                         lang=lang)
            return "asked_location"
        if not user.get("lang") and not user.get("langAsked"):
            users.update(wa_id, langAsked=True)
            if send_language_list(wa_id):
                return "asked_language"
        return welcome(user, lang)  # skipped the list: Hindi
    if kind == "audio":
        return start_transcription(user, msg)
    group = pictures.group_from_choice(msg.get("choice")) if kind == "interactive" else None
    if group == "back":
        ask_crop_group(wa_id, lang)
        return "asked_crop_group"
    if group:  # step 2 of the numbered crop menu: that group's photos
        if pictures.send_group_crops(wa_id, lang, group):
            users.update(wa_id, menu=menus.CROP)
        else:
            reply(wa_id, i18n.t(lang, "ask_crop_text"))
        return "asked_group_crops"
    chosen = pictures.crop_from_choice(msg.get("choice")) if kind == "interactive" else None
    if chosen:  # a tap on a crop picture or list row
        return complete(wa_id, msg.get("text") or "", typed=True, crop=chosen)
    if kind == "interactive" and msg.get("choice") == pictures.OTHER_CHOICE:
        reply(wa_id, i18n.t(lang, "ask_other_crop"))
        return "asked_other_crop"
    if kind == "interactive" and msg.get("choice") == pictures.MORE_CHOICE:
        if not pictures.send_fruit_list(wa_id, lang):
            reply(wa_id, i18n.t(lang, "ask_other_crop"))
        return "asked_more_crops"
    if step == "awaiting_crop":
        return complete(wa_id, msg.get("text") or "", typed=True)
    # registered
    if crops.find_crop(msg.get("text") or ""):
        return complete(wa_id, msg.get("text") or "", typed=True)
    return send_latest_or_status(user, now=now)


# --- steps ---------------------------------------------------------------------

def _place_hint(location):
    name = (location.get("name") or "").strip()
    if name:
        return name[:60]
    address = (location.get("address") or "").split(",")[0].strip()
    return address[:60]


def handle_location(user, location):
    wa_id = user["waId"]
    lang = i18n.lang_of(user)
    try:
        lat, lon = float(location.get("lat")), float(location.get("lon"))
    except (TypeError, ValueError):
        ask_location(wa_id, i18n.t(lang, "ask_location_again"), i18n.t(lang, "ask_location_again_text"),
                     lang=lang)
        return "bad_location"
    if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LON_RANGE[0] <= lon <= LON_RANGE[1]):
        outside = i18n.t(lang, "outside_india")
        ask_location(wa_id, outside, outside, "outside_india", lang)
        return "outside_india"

    lat_d, lon_d = Decimal(str(round(lat, 4))), Decimal(str(round(lon, 4)))
    hint = _place_hint(location)
    if user.get("step") == "registered" and user.get("farmId"):
        farms_table().update_item(
            Key={"farmId": user["farmId"]},
            UpdateExpression="SET lat = :a, lon = :o",
            ExpressionAttributeValues={":a": lat_d, ":o": lon_d},
        )
        users.update(wa_id, lat=lat_d, lon=lon_d, villageHint=hint)
        reply(wa_id, i18n.t(lang, "location_updated"))
        return "location_updated"

    users.update(wa_id, lat=lat_d, lon=lon_d, villageHint=hint, step="awaiting_crop", welcomed=True)
    ask_crop(wa_id, lang)
    return "asked_crop"


def ask_crop(wa_id, lang="hi"):
    """A voice note, then the crop picture buttons (numbered pictures where
    there are no buttons); the old text question if none of them could be sent."""
    spoken.say_key(wa_id, "ask_crop", lang)
    if config.numbered_menus():
        ask_crop_group(wa_id, lang)
        return
    reply(wa_id, i18n.t(lang, "ask_crop"))
    if not pictures.send_crop_cards(wa_id, lang):
        reply(wa_id, i18n.t(lang, "ask_crop_text"))


def ask_crop_group(wa_id, lang="hi"):
    """Numbered menus, step 1: the crop groups."""
    if pictures.send_group_menu(wa_id, lang, i18n.t(lang, "ask_group_number")):
        users.update(wa_id, menu=menus.CROP_GROUP)
    else:
        reply(wa_id, i18n.t(lang, "ask_crop_text"))


def start_transcription(user, msg):
    wa_id = user["waId"]
    lang = i18n.lang_of(user)
    audio = msg.get("audio") or {}
    media_format = MEDIA_FORMATS.get((audio.get("mime_type") or "").split(";")[0].strip().lower())
    if not audio.get("id") or not media_format:
        reply(wa_id, i18n.t(lang, "voice_failed"))
        return "unsupported_audio"
    try:
        data, _ = graph.download_media(audio["id"])
        job = f"hk-{wa_id}-{int(time.time() * 1000)}"
        bucket = os.environ["AUDIO_BUCKET"]
        key = f"whatsapp-in/{job}.{media_format}"
        _s3_client().put_object(Bucket=bucket, Key=key, Body=data,
                                ContentType=audio.get("mime_type") or "audio/ogg")
        _transcribe_client().start_transcription_job(
            TranscriptionJobName=job,
            LanguageCode="hi-IN",
            MediaFormat=media_format,
            Media={"MediaFileUri": f"s3://{bucket}/{key}"},
            OutputBucketName=bucket,
            OutputKey=f"transcripts/{job}.json",
        )
    except Exception:  # noqa: BLE001
        logger.exception("could not start transcription for a voice note")
        reply(wa_id, i18n.t(lang, "voice_failed"))
        return "voice_failed"
    users.update(wa_id, pendingJob=job)
    reply(wa_id, i18n.t(lang, "listening"))
    logger.info("transcription started job=%s", job)
    return "transcribing"


def complete(wa_id, said, typed=False, crop=None):
    """Finish sign-up (or change the crop) from a tapped crop, or transcribed or typed text."""
    user = users.get(wa_id) or {"waId": wa_id}
    lang = i18n.lang_of(user)
    crop = crop or crops.find_crop(said)
    if not crop:
        spoken.say_key(wa_id, "crop_not_understood", lang)
        reply(wa_id, texts.crop_not_understood(said if not typed or len(said) > 2 else "", lang=lang))
        return "crop_not_understood"
    if user.get("lat") is None or user.get("lon") is None:
        users.update(wa_id, step="awaiting_location")
        ask_location(wa_id, i18n.t(lang, "ask_location_again"), i18n.t(lang, "ask_location_again_text"),
                     lang=lang)
        return "asked_location"

    village = crops.display_village(crops.find_village(said) or user.get("village")
                                    or user.get("villageHint") or "")
    farm_id = user.get("farmId")
    lat, lon = Decimal(str(user["lat"])), Decimal(str(user["lon"]))
    if farm_id:
        farms_table().update_item(
            Key={"farmId": farm_id},
            UpdateExpression="SET crop = :c, village = :v, lat = :a, lon = :o",
            ExpressionAttributeValues={":c": crop, ":v": village, ":a": lat, ":o": lon},
        )
    else:
        farm_id = str(uuid.uuid4())
        farms_table().put_item(Item={
            "farmId": farm_id,
            "name": (user.get("name") or "किसान")[:60],
            "village": village,
            "crop": crop,
            "lat": lat,
            "lon": lon,
            "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "channel": "whatsapp",
            "waId": wa_id,  # never returned by GET /farms
        })
    users.update(wa_id, step="registered", farmId=farm_id, crop=crop, village=village, pendingJob="", menu="")
    name = i18n.crop_name(lang, crop)
    hindi = spoken.registered_script(crops.crop_hi(crop), village)
    spoken.say(wa_id, spoken.registered_script(name, village, lang), lang=lang, hindi=hindi)
    reply(wa_id, texts.registered(name, village, lang))
    logger.info("whatsapp farm saved farmId=%s crop=%s", farm_id, crop)
    return "registered"


def send_latest_or_status(user, now=None):
    """A registered farmer wrote again: resend tonight's alert if there is one."""
    wa_id, farm_id = user["waId"], user.get("farmId")
    today = datetime.fromtimestamp(now if now is not None else time.time(), IST).date().isoformat()
    if farm_id and not user.get("optedOut"):
        items = alerts_table().query(KeyConditionExpression=Key("farmId").eq(farm_id),
                                     ScanIndexForward=False, Limit=1).get("Items", [])
        alert = to_plain(items[0]) if items else None
        farm = to_plain(farms_table().get_item(Key={"farmId": farm_id}).get("Item") or {})
        if alert and alert.get("date") == today and alert.get("level") in ("risk", "severe") and farm:
            status = deliver.send_alert(wa_id, {**farm, **alert}, alert.get("audioKey"), user, now=now)
            return f"alert_{status}"
    lang = i18n.lang_of(user)
    reply(wa_id, texts.status(i18n.crop_name(lang, user.get("crop", "")), user.get("village", ""), lang))
    return "status"


_JOB_RE = re.compile(r"^hk-(\d{6,20})-\d+$")


def wa_id_from_job(job_name):
    match = _JOB_RE.match(job_name or "")
    return match.group(1) if match else None
