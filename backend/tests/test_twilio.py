"""WhatsApp through Twilio's sandbox, end to end.

Twilio's REST API is replaced by a recorder and Polly, Transcribe and Sarvam by
fakes; DynamoDB and S3 are moto. Incoming messages go through the real webhook
handler, signed the way Twilio signs them. Nothing here calls Twilio or AWS.
"""
import base64
import io
import json
import urllib.error
import urllib.parse
from email.message import Message

import pytest

from alerts import notify_whatsapp
from whatsapp import (config, deliver, flow, graph, i18n, menus, pictures, sarvam, spoken, transcribed, twilio,
                      users, webhook)
from test_whatsapp import BUCKET, NOW, FakePolly, FakeTranscribe, _alert_farm, aws  # noqa: F401

PHONE = "919812345678"
TOKEN = "test-auth-token"
HOST = "inkxtl702f.execute-api.ap-south-1.amazonaws.com"
URL = f"https://{HOST}/prod/whatsapp"
SANDBOX = "whatsapp:+14155238886"


class TwilioRecorder:
    """Stands in for Twilio's Messages API: records each message we would send."""

    def __init__(self):
        self.sent = []
        self.fail = False

    def post(self, fields):
        if self.fail:
            raise graph.GraphError("Twilio 400: refused")
        self.sent.append(dict(fields))
        return {"sid": f"SM{len(self.sent):032d}", "status": "queued"}

    def bodies(self):
        return [m.get("Body", "") for m in self.sent]

    def media(self):
        return [m for m in self.sent if "MediaUrl" in m]


@pytest.fixture
def tw(aws, monkeypatch):
    monkeypatch.setenv("WHATSAPP_PROVIDER", "twilio")
    monkeypatch.delenv("TWILIO_WHATSAPP_FROM", raising=False)
    monkeypatch.delenv("TWILIO_WEBHOOK_URL", raising=False)
    monkeypatch.setattr(config, "twilio_secret",
                        lambda name: {"account-sid": "AC0123456789abcdef", "auth-token": TOKEN}.get(name, ""))
    rec = TwilioRecorder()
    monkeypatch.setattr(twilio, "_post_form", rec.post)
    monkeypatch.setattr(twilio, "_s3", aws[1])
    polly, tr = FakePolly(), FakeTranscribe()
    monkeypatch.setattr(deliver, "_polly", polly)
    monkeypatch.setattr(flow, "_transcribe", tr)
    monkeypatch.setattr(transcribed, "_transcribe", tr)
    monkeypatch.setattr(pictures, "_media", {})
    monkeypatch.setattr(spoken, "_media", {})
    speech = []

    def fake_sarvam(text, lang):
        speech.append((lang, text))
        if rec.sarvam_down:
            raise sarvam.SarvamError("down")
        return b"ID3-sarvam"

    rec.sarvam_down = False
    monkeypatch.setattr(sarvam, "tts", fake_sarvam)
    rec.polly, rec.transcribe, rec.speech, rec.s3 = polly, tr, speech, aws[1]
    return rec


def form(sid, body="", **extra):
    fields = {"SmsMessageSid": sid, "NumMedia": "0", "ProfileName": "Ramesh", "SmsSid": sid,
              "WaId": PHONE, "SmsStatus": "received", "Body": body, "To": SANDBOX, "NumSegments": "1",
              "MessageSid": sid, "AccountSid": "AC0123456789abcdef", "From": f"whatsapp:+{PHONE}",
              "ApiVersion": "2010-04-01"}
    fields.update(extra)
    return fields


def event(fields, url=URL, token=TOKEN, b64=True, signature=None):
    pairs = list(fields.items())
    raw = urllib.parse.urlencode(pairs)
    sig = signature if signature is not None else twilio.expected_signature(url, pairs, token)
    return {"rawPath": "/prod/whatsapp", "rawQueryString": "",
            "headers": {"content-type": "application/x-www-form-urlencoded", "x-twilio-signature": sig,
                        "host": HOST},
            "requestContext": {"domainName": HOST, "stage": "prod", "http": {"method": "POST",
                                                                             "path": "/prod/whatsapp"}},
            "isBase64Encoded": b64,
            "body": base64.b64encode(raw.encode()).decode() if b64 else raw}


def send(fields, **kw):
    """Deliver one incoming Twilio message to the real webhook. Returns the HTTP answer."""
    return webhook.handler(event(fields, **kw))


def text(sid, body):
    return send(form(sid, body))


def location(sid, lat="31.9578", lon="77.1095"):
    return send(form(sid, "", Latitude=lat, Longitude=lon, Address="Kullu, Himachal Pradesh", Label=""))


def sign_up(tw, lang_number="1", crop_number="2", group_number="1"):
    text("SM1", "hi")
    text("SM2", lang_number)
    location("SM3")
    text("SM3g", group_number)
    return text("SM4", crop_number)


# --- signatures and the webhook answer ----------------------------------------------

def test_signature_matches_twilios_published_example():
    params = [("CallSid", "CA1234567890ABCDE"), ("Caller", "+12349013030"), ("Digits", "1234"),
              ("From", "+12349013030"), ("To", "+18005551212")]
    assert twilio.expected_signature("https://mycompany.com/myapp.php?foo=1&bar=2", params, "12345") == \
        "0/KCTR6DLpKmkAf8muzZqo1nDgQ="


def test_webhook_answers_twilio_with_empty_twiml(tw):
    answer = text("SM1", "hi")
    assert answer["statusCode"] == 200
    assert answer["headers"]["Content-Type"] == "text/xml"
    assert answer["body"] == '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'


@pytest.mark.parametrize("bad", ["wrong-token", "wrong-url", "missing"])
def test_webhook_rejects_requests_twilio_did_not_sign(tw, bad):
    fields = form("SM1", "hi")
    if bad == "wrong-token":
        answer = send(fields, token="not-the-token")
    elif bad == "wrong-url":
        answer = send(fields, url=f"https://{HOST}/prod/other")
    else:
        answer = send(fields, signature="")
    assert answer["statusCode"] == 401 and tw.sent == []
    assert users.get(PHONE) is None


def test_signature_works_whether_or_not_the_path_includes_the_stage(tw):
    ev = event(form("SM1", "hi"))
    ev["rawPath"] = "/whatsapp"  # some API Gateway setups leave the stage out of rawPath
    assert webhook.handler(ev)["statusCode"] == 200 and tw.sent


def test_a_fixed_webhook_url_setting_is_used_when_given(tw, monkeypatch):
    monkeypatch.setenv("TWILIO_WEBHOOK_URL", "https://himrakshak.example.in/whatsapp")
    assert send(form("SM1", "hi"))["statusCode"] == 401
    assert send(form("SM2", "hi"), url="https://himrakshak.example.in/whatsapp")["statusCode"] == 200


def test_plain_form_body_without_base64_also_works(tw):
    assert send(form("SM1", "hi"), b64=False)["statusCode"] == 200 and tw.sent


def test_delivery_status_callbacks_are_logged_not_answered(tw, caplog):
    caplog.set_level("INFO")
    status = {"MessageSid": "SM9", "MessageStatus": "undelivered", "ErrorCode": "63016",
              "AccountSid": "AC0123456789abcdef", "From": SANDBOX, "To": f"whatsapp:+{PHONE}"}
    assert send(status)["statusCode"] == 200
    assert tw.sent == [] and "status=undelivered error=63016" in caplog.text and PHONE not in caplog.text


def test_messages_are_ignored_when_twilio_is_not_the_provider(tw, monkeypatch):
    monkeypatch.setenv("WHATSAPP_PROVIDER", "meta")
    assert text("SM1", "hi")["statusCode"] == 200 and tw.sent == []


# --- the whole sign-up ---------------------------------------------------------------

def test_first_message_gets_the_numbered_language_list(tw):
    text("SM1", "hi")
    voice, menu = tw.sent
    assert voice["MediaUrl"].startswith(f"https://{BUCKET}.s3.") and "whatsapp-out/" in voice["MediaUrl"]
    assert "Body" not in voice  # one media item, no caption on a voice note
    assert menu["Body"].startswith(i18n.LIST_BODY_NUMBER)
    for n, (code, own, _) in enumerate(i18n.LANGUAGES, 1):
        assert f"*{n}*  {own}" in menu["Body"]
    assert all(m["From"] == SANDBOX and m["To"] == f"whatsapp:+{PHONE}" for m in tw.sent)
    assert tw.polly.calls[-1]["Text"] == i18n.SPOKEN_CHOOSE_NUMBER
    assert users.get(PHONE)["menu"] == "language"


def test_full_sign_up_in_hindi(tw):
    assert text("SM1", "hi")["statusCode"] == 200
    tw.sent.clear()
    text("SM2", "1")
    assert users.get(PHONE)["lang"] == "hi"
    assert tw.sent[-1]["Body"] == i18n.t("hi", "hello_name", name="Ramesh") + i18n.t("hi", "intro") + \
        "\n\n" + i18n.t("hi", "start_paperclip")
    assert tw.polly.calls[-1]["Text"] == spoken.SCRIPTS["welcome_paperclip"]
    tw.sent.clear()

    location("SM3")
    voice, groups = tw.sent
    assert "MediaUrl" in voice and "Body" not in voice
    assert tw.polly.calls[-1]["Text"] == spoken.SCRIPTS["ask_group_number"]
    # The groups picture goes once its photos are in; until then the numbered list goes alone.
    assert ("crop_groups.jpg" in groups.get("MediaUrl", "")) == pictures.has_picture(pictures.GROUPS_PICTURE)
    assert groups["Body"].endswith(i18n.t("hi", "ask_group_number"))
    for n, (_, key, _) in enumerate(pictures.GROUPS, 1):
        assert f"*{n}*  {i18n.t('hi', key)}" in groups["Body"]
    assert f"*0*  {i18n.t('hi', 'row_other')}" in groups["Body"]
    assert users.get(PHONE)["menu"] == "crop_group"
    tw.sent.clear()

    text("SM3g", "1")  # the main crops
    (main,) = tw.sent
    assert "crop_group_main.jpg" in main["MediaUrl"]
    for n, crop in enumerate(pictures.all_crops()[:6], 1):
        assert f"*{n}*  {i18n.crop_name('hi', crop)}" in main["Body"]
    assert f"*7*  {i18n.t('hi', 'other_vegetables')}" in main["Body"]
    assert main["Body"].endswith(i18n.t("hi", "group_crop_body"))
    assert users.get(PHONE)["menu"] == "crop"
    tw.sent.clear()

    text("SM4", "2")  # potato
    user = users.get(PHONE)
    assert user["step"] == "registered" and user["crop"] == "potato" and user["menu"] == ""
    farm = aws_farm(tw, user["farmId"])
    assert farm["crop"] == "potato" and farm["channel"] == "whatsapp"
    assert tw.sent[-1]["Body"].startswith("धन्यवाद! आपका खेत जुड़ गया: फ़सल आलू")


def aws_farm(tw, farm_id):
    from common.db import farms_table, to_plain
    return to_plain(farms_table().get_item(Key={"farmId": farm_id})["Item"])


@pytest.mark.parametrize("lang", i18n.CODES)
def test_sign_up_works_and_reads_cleanly_in_every_language(tw, lang):
    number = str(i18n.CODES.index(lang) + 1)
    text("SM1", "hi")
    text("SM2", number)
    location("SM3")
    text("SM3g", "4")  # fruit
    text("SM4", "18")  # 18 in the numbered list: mango
    user = users.get(PHONE)
    assert user["lang"] == lang and user["crop"] == pictures.all_crops()[17] == "mango"
    for body in tw.bodies():
        assert "{" not in body and "}" not in body and "None" not in body and len(body) <= twilio.MAX_BODY
    assert tw.sent[-1]["Body"] == i18n.t(lang, "registered", crop=i18n.crop_name(lang, "mango"),
                                         place=i18n.t(lang, "registered_place", village="Kullu"))
    voices = [m for m in tw.media() if "Body" not in m]
    assert len(voices) == 4  # language list, welcome, crop group question, farm saved
    if lang not in ("hi", "en"):
        assert [l for l, _ in tw.speech] == [lang, lang, lang]  # Sarvam, in their own language


def test_regional_voice_falls_back_to_hindi_when_sarvam_is_down(tw):
    tw.sarvam_down = True
    text("SM1", "hi")
    text("SM2", "6")  # Tamil
    assert tw.sent[-1]["Body"].startswith("வணக்கம் Ramesh!")
    assert tw.polly.calls[-1]["Text"] == spoken.SCRIPTS["welcome_paperclip"]


def test_number_zero_asks_for_the_crop_name_and_a_typed_name_works(tw):
    text("SM1", "hi")
    text("SM2", "2")  # English
    location("SM3")
    text("SM4", "0")  # 0 works at the group step too
    assert tw.sent[-1]["Body"] == i18n.t("en", "ask_other_crop")
    text("SM5", "sugarcane")
    assert users.get(PHONE)["crop"] == "sugarcane"


def test_a_number_not_on_the_list_is_asked_again(tw):
    text("SM1", "hi")
    assert flow_outcome(tw, "SM2", "42") == "wrong_number"
    assert tw.sent[-1]["Body"] == i18n.LIST_WRONG_NUMBER
    text("SM3", "4")  # Marathi
    location("SM4")
    assert flow_outcome(tw, "SM5", "7") == "wrong_number"  # only groups 1-4 at this step
    assert tw.sent[-1]["Body"] == i18n.t("mr", "wrong_number")
    text("SM6", "2")  # vegetables
    assert flow_outcome(tw, "SM7", "77") == "wrong_number"
    assert tw.sent[-1]["Body"] == i18n.t("mr", "wrong_number")
    assert users.get(PHONE)["step"] == "awaiting_crop"


def test_each_group_shows_its_own_crops_with_their_fixed_numbers_and_hash_goes_back(tw):
    text("SM1", "hi")
    text("SM2", "2")  # English
    location("SM3")
    text("SM4", "2")  # vegetables
    body = tw.sent[-1]["Body"]
    assert ("crop_group_vegetables.jpg" in tw.sent[-1].get("MediaUrl", "")) == pictures.has_picture("crop_group_vegetables")
    for crop in ("cauliflower", "cabbage", "brinjal", "chilli", "onion", "garlic", "spinach"):
        n = menus.number_for(pictures.choice_id(crop))
        assert f"*{n}*  {i18n.crop_name('en', crop)}" in body
    assert "*1*  " not in body and "*16*  " not in body  # no wheat, no banana here
    text("SM5", "#")
    assert tw.sent[-1]["Body"].endswith(i18n.t("en", "ask_group_number"))
    assert users.get(PHONE)["menu"] == "crop_group"
    text("SM6", "3")  # pulses and grains
    assert ("crop_group_pulses.jpg" in tw.sent[-1].get("MediaUrl", "")) == pictures.has_picture("crop_group_pulses")
    text("SM7", "22")  # rajma
    assert users.get(PHONE)["crop"] == "rajma"


def test_a_crop_name_or_a_number_from_another_group_still_works(tw):
    text("SM1", "hi")
    text("SM2", "1")
    location("SM3")
    text("SM4", "aloo")  # typed at the group step
    assert users.get(PHONE)["crop"] == "potato"


def test_any_crop_number_works_once_a_group_is_open(tw):
    text("SM1", "hi")
    text("SM2", "1")
    location("SM3")
    text("SM4", "4")  # fruit
    text("SM5", "3")  # mustard, from the main group
    assert users.get(PHONE)["crop"] == "mustard"


def flow_outcome(tw, sid, body):
    """Run one message through the flow directly, to see its outcome."""
    msgs = twilio.incoming_messages(list(form(sid, body).items()))
    return flow.handle(msgs[0], now=NOW)


def test_skipping_the_language_list_with_words_goes_on_in_hindi(tw):
    text("SM1", "hi")
    text("SM2", "namaste")
    assert users.get(PHONE).get("lang") is None
    assert tw.sent[-1]["Body"].startswith("नमस्ते Ramesh जी!")


def test_a_bad_location_is_refused(tw):
    text("SM1", "hi")
    text("SM2", "1")
    send(form("SM3", "", Latitude="51.5", Longitude="-0.12", Address="London"))
    assert tw.sent[-1]["Body"] == i18n.t("hi", "outside_india")
    assert users.get(PHONE)["step"] == "awaiting_location"


def test_a_number_after_sign_up_does_not_change_the_crop(tw):
    sign_up(tw)
    text("SM5", "5")
    assert users.get(PHONE)["crop"] == "potato"
    assert tw.sent[-1]["Body"].startswith("आपका खेत जुड़ा हुआ है")


def test_language_word_brings_the_numbered_list_back(tw):
    sign_up(tw)
    text("SM5", "language")
    assert tw.sent[-1]["Body"].startswith(i18n.LIST_BODY_NUMBER)
    text("SM6", "9")  # Punjabi
    assert users.get(PHONE)["lang"] == "pa"
    assert tw.sent[-1]["Body"] == i18n.t("pa", "language_changed")


def test_stop_and_start(tw):
    sign_up(tw)
    text("SM5", "STOP")
    assert users.get(PHONE)["optedOut"] is True and tw.sent[-1]["Body"] == i18n.t("hi", "stopped")
    text("SM6", "start")
    assert users.get(PHONE)["optedOut"] is False and tw.sent[-1]["Body"] == i18n.t("hi", "restarted")


def test_when_the_pictures_fail_the_numbers_still_come_as_text(tw):
    text("SM1", "hi")
    text("SM2", "2")
    real = twilio.upload_media

    def no_pictures(data, mime, filename):
        if mime == "image/jpeg":
            raise graph.GraphError("upload refused")
        return real(data, mime, filename)

    pictures._media.clear()
    twilio_upload = pytest.MonkeyPatch()
    twilio_upload.setattr(twilio, "upload_media", no_pictures)
    try:
        location("SM3")
    finally:
        twilio_upload.undo()
    groups = tw.sent[-1]
    assert "MediaUrl" not in groups and groups["Body"].endswith(i18n.t("en", "ask_group_number"))
    assert f"*1*  {i18n.t('en', 'sec_main')}" in groups["Body"]
    twilio_upload.setattr(twilio, "upload_media", no_pictures)
    try:
        text("SM4", "1")
    finally:
        twilio_upload.undo()
    main = tw.sent[-1]
    assert "MediaUrl" not in main and "*1*  Wheat" in main["Body"] and "*7*  Other vegetables" in main["Body"]
    text("SM5", "1")
    assert users.get(PHONE)["crop"] == "wheat"


def test_when_twilio_refuses_everything_the_farmer_is_not_left_hanging(tw):
    text("SM1", "hi")
    tw.fail = True
    assert flow_outcome(tw, "SM2", "1") == "language_set"  # nothing raised
    tw.fail = False


# --- voice notes from the farmer ----------------------------------------------------

def test_a_voice_note_is_downloaded_from_twilio_and_transcribed(tw, monkeypatch):
    text("SM1", "hi")
    text("SM2", "1")
    location("SM3")
    fetched = []
    monkeypatch.setattr(twilio, "download_media", lambda url, max_bytes=0: fetched.append(url) or
                        (b"OggS-voice", "audio/ogg"))
    media_url = "https://api.twilio.com/2010-04-01/Accounts/AC0123456789abcdef/Messages/MM1/Media/ME1"
    send(form("SM4", "", NumMedia="1", MediaUrl0=media_url, MediaContentType0="audio/ogg"))
    assert fetched == [media_url]
    job = tw.transcribe.started[-1]
    assert job["LanguageCode"] == "hi-IN" and job["MediaFormat"] == "ogg"
    assert tw.sent[-1]["Body"] == i18n.t("hi", "listening")


class _Response(io.BytesIO):
    def __init__(self, data, content_type):
        super().__init__(data)
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_media_download_uses_basic_auth_then_follows_the_redirect_without_it(tw, monkeypatch):
    calls = []
    media_url = "https://api.twilio.com/2010-04-01/Accounts/AC0123456789abcdef/Messages/MM1/Media/ME1"
    cdn = "https://media.twiliocdn.com/files/ME1?sig=abc"

    class Opener:
        def open(self, request, timeout):
            calls.append(("twilio", request.full_url, request.get_header("Authorization")))
            headers = Message()
            headers["Location"] = cdn
            raise urllib.error.HTTPError(request.full_url, 307, "Temporary Redirect", headers, None)

    def urlopen(url, timeout):
        calls.append(("cdn", url, None))
        return _Response(b"OggS-voice", "audio/ogg")

    monkeypatch.setattr(twilio.urllib.request, "build_opener", lambda *handlers: Opener())
    monkeypatch.setattr(twilio.urllib.request, "urlopen", urlopen)
    assert twilio.download_media(media_url) == (b"OggS-voice", "audio/ogg")
    expected = "Basic " + base64.b64encode(f"AC0123456789abcdef:{TOKEN}".encode()).decode()
    assert calls == [("twilio", media_url, expected), ("cdn", cdn, None)]


def test_media_download_refuses_urls_that_are_not_twilios(tw):
    with pytest.raises(graph.GraphError):
        twilio.download_media("https://evil.example.com/voice.ogg")


# --- alerts ---------------------------------------------------------------------------

def _registered(tw, monkeypatch, lang_number="1"):
    monkeypatch.setattr(users.time, "time", lambda: NOW)  # the farmer writes at NOW
    sign_up(tw, lang_number)
    tw.sent.clear()
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)  # the alert goes an hour later
    return users.get(PHONE)["farmId"]


def test_alert_goes_as_text_then_a_voice_note_through_twilio(tw, monkeypatch):
    farm_id = _registered(tw, monkeypatch)
    out = notify_whatsapp.handler(_alert_farm(farm_id))
    assert out["whatsapp"] == "sent"
    alert, voice = tw.sent
    assert alert["Body"].startswith("⚠️ पाले की चेतावनी") and "-1.5°C" in alert["Body"]
    assert "MediaUrl" in voice and "Body" not in voice
    key = urllib.parse.urlparse(voice["MediaUrl"]).path.lstrip("/")
    obj = tw.s3.get_object(Bucket=BUCKET, Key=key)
    assert obj["ContentType"] == "audio/ogg" and obj["Body"].read() == b"OggS-kajal"
    assert PHONE not in json.dumps(out)


def test_alert_in_a_regional_language_uses_sarvam_mp3(tw, monkeypatch):
    farm_id = _registered(tw, monkeypatch, lang_number="5")  # Telugu
    notify_whatsapp.handler(_alert_farm(farm_id))
    alert, voice = tw.sent
    assert alert["Body"].startswith("⚠️ మంచు హెచ్చరిక")
    key = urllib.parse.urlparse(voice["MediaUrl"]).path.lstrip("/")
    assert tw.s3.get_object(Bucket=BUCKET, Key=key)["ContentType"] == "audio/mpeg"


def test_safe_night_note_goes_as_text_then_a_voice_note_through_twilio(tw, monkeypatch):
    farm_id = _registered(tw, monkeypatch)
    farm = {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7, "audioKey": None}
    assert notify_whatsapp.handler(farm)["whatsapp"] == "sent"
    note, voice = tw.sent
    assert note["Body"].startswith("✅ आज रात पाले का खतरा नहीं है।") and "9.7" in note["Body"]
    assert "MediaUrl" in voice and "Body" not in voice


def test_alert_outside_the_24_hour_window_is_not_sent(tw, monkeypatch):
    farm_id = _registered(tw, monkeypatch)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 2 * 86400)
    monkeypatch.setenv("WHATSAPP_ALERT_TEMPLATE", "frost_alert")  # a Meta template; not used on Twilio
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "outside_window"
    assert tw.sent == []


def test_alert_is_reported_failed_when_twilio_refuses(tw, monkeypatch):
    farm_id = _registered(tw, monkeypatch)
    tw.fail = True
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "failed"


def test_writing_again_resends_tonights_alert(tw, monkeypatch):
    farm_id = _registered(tw, monkeypatch)
    from decimal import Decimal

    from common.db import alerts_table
    from datetime import datetime

    from alerts.forecast import IST
    today = datetime.fromtimestamp(NOW, IST).date().isoformat()
    item = json.loads(json.dumps({**_alert_farm(farm_id), "date": today}), parse_float=Decimal)
    alerts_table().put_item(Item=item)
    monkeypatch.setattr(flow.time, "time", lambda: NOW)
    text("SM9", "kya haal hai")
    assert any(b.startswith("⚠️ पाले की चेतावनी") for b in tw.bodies())


# --- settings ---------------------------------------------------------------------

def test_twilio_is_the_default_provider_and_needs_both_secrets(monkeypatch):
    monkeypatch.delenv("WHATSAPP_PROVIDER", raising=False)
    assert config.provider() == "twilio" and config.numbered_menus()
    monkeypatch.setattr(config, "twilio_secret", lambda name: "x" if name == "account-sid" else "")
    assert not config.enabled()
    monkeypatch.setattr(config, "twilio_secret", lambda name: "x")
    assert config.enabled()


def test_twilio_secrets_come_from_ssm_securestring(monkeypatch):
    from moto import mock_aws
    import boto3

    with mock_aws():
        ssm = boto3.client("ssm", region_name="ap-south-1")
        ssm.put_parameter(Name="/himrakshak/twilio/account-sid", Value="AC1", Type="SecureString")
        ssm.put_parameter(Name="/himrakshak/twilio/auth-token", Value="tok", Type="SecureString")
        monkeypatch.setattr(config, "_ssm", ssm)
        monkeypatch.delenv("TWILIO_SSM_PREFIX", raising=False)
        config.reset_cache()
        assert config.twilio_secret("account-sid") == "AC1" and config.twilio_secret("auth-token") == "tok"
        config.reset_cache()


def test_sender_number_is_a_setting(monkeypatch):
    monkeypatch.setenv("TWILIO_WHATSAPP_FROM", "+919900000000")
    assert config.twilio_from() == "whatsapp:+919900000000"
    monkeypatch.delenv("TWILIO_WHATSAPP_FROM")
    assert config.twilio_from() == SANDBOX


def test_every_menu_number_maps_back_to_its_choice():
    for n, code in enumerate(i18n.CODES, 1):
        assert menus.choice_for(str(n), menus.LANGUAGE) == f"lang:{code}"
        assert menus.number_for(f"lang:{code}") == n
    for n, crop in enumerate(pictures.all_crops(), 1):
        assert menus.choice_for(str(n), menus.CROP) == f"crop:{crop}"
        assert menus.number_for(f"crop:{crop}") == n
    assert menus.choice_for("0", menus.CROP) == pictures.OTHER_CHOICE
    assert menus.choice_for(" 3. ", menus.CROP) == "crop:mustard"
    for n, (group, _, _) in enumerate(pictures.GROUPS, 1):
        assert menus.choice_for(str(n), menus.CROP_GROUP) == f"group:{group}"
        assert menus.number_for(f"group:{group}") == n
    assert menus.choice_for("0", menus.CROP_GROUP) == pictures.OTHER_CHOICE
    assert menus.choice_for("5", menus.CROP_GROUP) is None
    assert menus.choice_for("#", menus.CROP) == menus.choice_for(" # ", menus.CROP_GROUP) == pictures.BACK_CHOICE
    assert menus.choice_for("#", menus.LANGUAGE) is None
    for junk in ("", "abc", "11", "-1", "999", "2a"):
        assert menus.choice_for(junk, menus.LANGUAGE) is None


def test_every_group_lists_each_numbered_crop_once():
    in_groups = [c for _, _, cs in pictures.GROUPS for c in cs]
    assert sorted(in_groups) == sorted(pictures.all_crops())
    assert all(len(cs) <= 8 for _, _, cs in pictures.GROUPS)  # big tiles, no clutter


@pytest.mark.parametrize("name", ["crop_group_main"] + [c for c, _, _ in pictures.CARDS])
def test_main_crop_pictures_ship_with_the_code_and_are_small_enough(name):
    size = (pictures.IMAGES / f"{name}.jpg").stat().st_size
    assert 10_000 < size < 1_000_000


def test_every_picture_that_ships_is_small_enough_and_has_its_photos_credited():
    credits = (pictures.IMAGES.parents[2] / "assets" / "crop_photos" / "CREDITS.md").read_text()
    for image in pictures.IMAGES.glob("*.jpg"):
        assert 10_000 < image.stat().st_size < 1_000_000, image.name
    for photo in (pictures.IMAGES.parents[2] / "assets" / "crop_photos").glob("*.jpg"):
        assert f"| {photo.name} |" in credits, photo.name


def test_a_group_without_its_photo_grid_gets_its_numbered_list_alone(tw, monkeypatch):
    monkeypatch.setattr(pictures, "has_picture", lambda name: False)
    text("SM1", "hi")
    text("SM2", "2")  # English
    location("SM3")
    assert "MediaUrl" not in tw.sent[-1]
    text("SM4", "1")  # main crops
    body = tw.sent[-1]["Body"]
    assert "MediaUrl" not in tw.sent[-1]
    assert f"*2*  {i18n.crop_name('en', 'potato')}" in body and body.endswith(i18n.t("en", "group_crop_body"))
    text("SM5", "2")
    assert users.get(PHONE)["crop"] == "potato"


def test_shared_location_with_a_plus_code_label_saves_just_the_village(tw):
    text("SM1", "hi")
    text("SM2", "2")  # English
    send(form("SM3", "", Latitude="32.2281", Longitude="78.0723",
              Label="63HC+9XF, Near Kaza Monastery, Kaza, Kaza Khas, Himachal Pradesh 172114",
              Address="63HC+9XF, Near Kaza Monastery, Kaza, Kaza Khas, Himachal Pradesh 172114"))
    text("SM3g", "1")
    text("SM4", "2")
    user = users.get(PHONE)
    assert user["village"] == "Kaza"
    assert aws_farm(tw, user["farmId"])["village"] == "Kaza"
    assert "63HC" not in tw.sent[-1]["Body"] and "Kaza" in tw.sent[-1]["Body"]
