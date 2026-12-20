"""WhatsApp farmer flow: webhook, sign-up conversation, voice transcription and alert delivery.

Meta's Graph API is replaced by a recorder, Polly and Transcribe by fakes, and
DynamoDB/S3/SSM by moto. Nothing here talks to Meta or AWS.
"""
import base64
import hashlib
import hmac
import json
from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from alerts import notify_whatsapp
from common import db
from whatsapp import (config, crops, deliver, flow, graph, parse, pictures, signature, spoken, transcribed,
                      users, webhook)

BUCKET = "himrakshak-audio-123456789012"
PHONE = "919812345678"
NOW = 1_797_000_000  # a fixed epoch second
SECRETS = {"access-token": "test-token", "app-secret": "test-app-secret", "verify-token": "test-verify"}


class Recorder:
    """Stands in for whatsapp.graph: records what would have been sent."""

    def __init__(self):
        self.sent = []
        self.uploads = []
        self.fail_upload_mime = set()
        self.fail_interactive = set()

    def send_text(self, to, text):
        self.sent.append(("text", to, text))
        return "wamid.t"

    def send_audio(self, to, media_id, voice=False):
        self.sent.append(("audio", to, media_id, voice))
        return "wamid.a"

    def send_location_request(self, to, body):
        if "location" in self.fail_interactive:
            raise graph.GraphError("interactive refused")
        self.sent.append(("location_request", to, body))
        return "wamid.loc"

    def send_buttons(self, to, body, buttons, image_id=None):
        if "buttons" in self.fail_interactive:
            raise graph.GraphError("interactive refused")
        self.sent.append(("buttons", to, body, list(buttons), image_id))
        return "wamid.btn"

    def send_list(self, to, body, button, sections):
        if "list" in self.fail_interactive:
            raise graph.GraphError("interactive refused")
        rows = [row[:2] for _, section_rows in sections for row in section_rows]
        self.sent.append(("list", to, body, button, rows, [title for title, _ in sections]))
        return "wamid.list"

    def send_template(self, to, name, language, params):
        self.sent.append(("template", to, name, language, list(params)))
        return "wamid.tpl"

    def upload_media(self, data, mime, filename):
        if mime in self.fail_upload_mime:
            raise graph.GraphError("upload refused")
        self.uploads.append((mime, filename, data))
        return f"media-{len(self.uploads)}"

    def download_media(self, media_id):
        return b"OggS-fake-voice", "audio/ogg"

    def texts(self):
        """What the farmer reads: plain texts and the body of location requests."""
        return [s[2] for s in self.sent if s[0] in ("text", "location_request")]

    def kinds(self):
        return [s[0] for s in self.sent]


class FakePolly:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def synthesize_speech(self, **kw):
        self.calls.append(kw)
        if self.fail:
            raise RuntimeError("polly down")

        class Body:
            def read(self):
                return b"OggS-kajal"
        return {"AudioStream": Body()}


class FakeTranscribe:
    def __init__(self):
        self.started, self.deleted = [], []

    def start_transcription_job(self, **kw):
        self.started.append(kw)
        return {}

    def delete_transcription_job(self, **kw):
        self.deleted.append(kw["TranscriptionJobName"])
        return {}


@pytest.fixture(autouse=True)
def meta_provider(monkeypatch):
    """These tests cover Meta's Cloud API; Twilio's sandbox is tested in test_twilio.py."""
    monkeypatch.setenv("WHATSAPP_PROVIDER", "meta")


@pytest.fixture
def aws(monkeypatch):
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="ap-south-1")
        db._resource = ddb
        ddb.create_table(TableName="Farms", BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": "farmId", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "farmId", "KeyType": "HASH"}])
        ddb.create_table(TableName="Alerts", BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": "farmId", "AttributeType": "S"},
                                               {"AttributeName": "date", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "farmId", "KeyType": "HASH"},
                                    {"AttributeName": "date", "KeyType": "RANGE"}])
        ddb.create_table(TableName="WhatsAppUsers", BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": "waId", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "waId", "KeyType": "HASH"}])
        s3 = boto3.client("s3", region_name="ap-south-1")
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        for mod in (flow, transcribed, deliver):
            monkeypatch.setattr(mod, "_s3", s3)
        yield ddb, s3
        db._resource = None


@pytest.fixture
def wa(monkeypatch):
    """WhatsApp configured, with Meta replaced by a recorder."""
    monkeypatch.setenv("WHATSAPP_PROVIDER", "meta")  # Twilio has its own tests (test_twilio.py)
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "1551703414696517")
    monkeypatch.delenv("WHATSAPP_ALERT_TEMPLATE", raising=False)
    monkeypatch.setattr(config, "secret", lambda name: SECRETS.get(name, ""))
    rec = Recorder()
    for name in ("send_text", "send_audio", "send_template", "upload_media", "download_media",
                 "send_location_request", "send_buttons", "send_list"):
        monkeypatch.setattr(graph, name, getattr(rec, name))
    polly, tr = FakePolly(), FakeTranscribe()
    monkeypatch.setattr(deliver, "_polly", polly)
    monkeypatch.setattr(flow, "_transcribe", tr)
    monkeypatch.setattr(transcribed, "_transcribe", tr)
    rec.polly, rec.transcribe = polly, tr
    monkeypatch.setattr(pictures, "_media", {})
    monkeypatch.setattr(spoken, "_media", {})
    return rec


def text_msg(body, mid, name="Ramesh"):
    return {"id": mid, "from": PHONE, "name": name, "type": "text", "text": body}


def location_msg(mid, lat=31.9578, lon=77.1095, name="", address="Kullu, Himachal Pradesh"):
    return {"id": mid, "from": PHONE, "name": "Ramesh", "type": "location",
            "location": {"lat": lat, "lon": lon, "name": name, "address": address}}


def tap_msg(mid, choice, title):
    return {"id": mid, "from": PHONE, "name": "Ramesh", "type": "interactive", "choice": choice, "text": title}


def voice_msg(mid):
    return {"id": mid, "from": PHONE, "name": "Ramesh", "type": "audio",
            "audio": {"id": "media-in-1", "mime_type": "audio/ogg; codecs=opus", "voice": True}}


def begin(rec, lang="hi"):
    """First message (the language list comes back), then a tap on a language.
    What the list sent is cleared, so each test sees sign-up from the welcome on."""
    assert flow.handle(text_msg("hi", "m0"), now=NOW) == "asked_language"
    rec.sent.clear()
    rec.uploads.clear()
    rec.polly.calls.clear()
    return flow.handle(tap_msg("m1", f"lang:{lang}", lang), now=NOW)


def sign_up(rec, crop_text="aloo"):
    begin(rec)
    flow.handle(location_msg("m2"), now=NOW)
    return flow.handle(text_msg(crop_text, "m3"), now=NOW)


# --- pure helpers ------------------------------------------------------------------

def test_signature_matches_meta_hmac():
    body = b'{"entry":[]}'
    good = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert signature.is_valid(body, good, "s3cret")
    assert not signature.is_valid(body, good, "other")
    assert not signature.is_valid(body + b" ", good, "s3cret")
    assert not signature.is_valid(body, "", "s3cret")
    assert not signature.is_valid(body, good, "")  # no app secret configured -> reject


def test_parse_reads_text_location_audio_and_skips_statuses():
    payload = {"entry": [{"changes": [
        {"field": "messages", "value": {
            "contacts": [{"wa_id": PHONE, "profile": {"name": "Ramesh"}}],
            "messages": [
                {"from": PHONE, "id": "a", "timestamp": "1", "type": "text", "text": {"body": "hi"}},
                {"from": PHONE, "id": "b", "type": "location",
                 "location": {"latitude": 31.9, "longitude": 77.1, "name": "Farm"}},
                {"from": PHONE, "id": "c", "type": "audio",
                 "audio": {"id": "m", "mime_type": "audio/ogg; codecs=opus", "voice": True}},
                {"from": "not-a-number", "id": "d", "type": "text", "text": {"body": "x"}},
            ]}},
        {"field": "messages", "value": {"statuses": [{"id": "s", "status": "delivered"}]}},
    ]}]}
    msgs = parse.incoming_messages(payload)
    assert [m["type"] for m in msgs] == ["text", "location", "audio"]
    assert msgs[0]["name"] == "Ramesh" and msgs[0]["text"] == "hi"
    assert msgs[1]["location"]["lat"] == 31.9
    assert msgs[2]["audio"]["voice"] is True


@pytest.mark.parametrize("said, crop, village", [
    ("मेरी फसल आलू है और गांव मोगा है।", "potato", "मोगा"),
    ("सरसों की खेती है, गाँव का नाम हिसार", "mustard", "हिसार"),
    ("Mustard, village Hisar", "mustard", "hisar"),
    ("मैं कुल्लू गांव से हूं, सेब की खेती", "apple", "कुल्लू"),
    ("पत्ता गोभी", "cabbage", None),
    ("फूल गोभी", "cauliflower", None),
    ("aloo", "potato", None),
    ("kuch nahi", None, None),
])
def test_crop_and_village_from_hindi_or_hinglish(said, crop, village):
    assert crops.find_crop(said) == crop
    assert crops.find_village(said) == village


def test_24_hour_window_has_a_safety_margin():
    assert users.in_window({"lastInboundAt": NOW}, now=NOW + 23 * 3600)
    assert not users.in_window({"lastInboundAt": NOW}, now=NOW + 24 * 3600 - 60)
    assert not users.in_window({}, now=NOW)


# --- sign-up conversation -------------------------------------------------------------

def kinds(rec):
    return [s[0] for s in rec.sent]


def test_every_sign_up_question_comes_as_a_hindi_voice_note_first(aws, wa):
    begin(wa)
    assert kinds(wa) == ["audio", "location_request"]
    flow.handle(location_msg("m2"), now=NOW)
    assert kinds(wa)[2:4] == ["audio", "text"]  # then the crop pictures
    flow.handle(text_msg("aloo", "m3"), now=NOW)
    assert kinds(wa)[-2:] == ["audio", "text"]
    assert kinds(wa).count("audio") == 3
    assert all(s[3] is True for s in wa.sent if s[0] == "audio")  # real voice notes
    spoken_texts = [c["Text"] for c in wa.polly.calls]
    assert spoken_texts[:2] == [spoken.SCRIPTS["welcome"], spoken.SCRIPTS["ask_crop"]]
    assert "आलू" in spoken_texts[2] and "कुल्लू" in spoken_texts[2]  # village spoken in Hindi
    assert all(c["OutputFormat"] == "ogg_opus" and c["VoiceId"] == "Kajal" for c in wa.polly.calls)


def test_the_same_question_is_uploaded_once_and_reused(aws, wa):
    begin(wa)
    flow.handle(text_msg("hello", "m2"), now=NOW)
    flow.handle(text_msg("aloo", "m3"), now=NOW)  # still no location: asked again
    oggs = [u for u in wa.uploads if u[0] == "audio/ogg"]  # pictures are image/jpeg
    assert len(oggs) == 2  # welcome once, "send the location" once
    assert len(wa.polly.calls) == 2
    assert kinds(wa) == ["audio", "location_request"] * 3


def test_cached_voice_notes_expire_after_a_day(aws, wa):
    assert spoken.say(PHONE, "पहले लोकेशन भेजिए।", now=NOW)
    assert spoken.say(PHONE, "पहले लोकेशन भेजिए।", now=NOW + spoken.MEDIA_TTL_SECONDS + 1)
    assert len(wa.uploads) == 2


@pytest.mark.parametrize("break_it", ["polly", "upload"])
def test_questions_still_go_as_text_when_the_voice_note_fails(aws, wa, break_it):
    if break_it == "polly":
        wa.polly.fail = True
    else:
        wa.fail_upload_mime.add("audio/ogg")
    assert sign_up(wa) == "registered"
    assert "audio" not in kinds(wa) and kinds(wa)[0] == "location_request"
    assert aws[0].Table("Farms").scan()["Items"][0]["crop"] == "potato"


def test_wrong_answers_are_spoken_too(aws, wa):
    begin(wa)
    assert flow.handle(location_msg("m2", lat=51.5, lon=-0.12), now=NOW) == "outside_india"
    flow.handle(location_msg("m3"), now=NOW)
    assert flow.handle(text_msg("kuch nahi pata", "m4"), now=NOW) == "crop_not_understood"
    spoken_texts = [c["Text"] for c in wa.polly.calls]
    assert spoken.SCRIPTS["outside_india"] in spoken_texts
    assert spoken_texts[-1] == spoken.SCRIPTS["crop_not_understood"]


def test_spoken_scripts_are_short_and_have_nothing_unreadable():
    lines = list(spoken.SCRIPTS.values()) + [spoken.registered_script("किन्नू / नींबू", "Moga")]
    for line in lines:
        assert len(line) < 220
        assert not any(ch in line for ch in "📎🎤/*_#\"")
    assert "किन्नू या नींबू" in lines[-1] and "मोगा" in lines[-1]

def test_sign_up_by_location_then_typed_crop_saves_a_farm(aws, wa):
    ddb, _ = aws
    assert begin(wa) == "language_set"
    assert "नमस्ते Ramesh जी" in wa.texts()[-1]
    assert flow.handle(location_msg("m2"), now=NOW) == "asked_crop"
    assert flow.handle(text_msg("aloo", "m3"), now=NOW) == "registered"

    farms = ddb.Table("Farms").scan()["Items"]
    assert len(farms) == 1
    farm = farms[0]
    assert farm["crop"] == "potato" and farm["village"] == "Kullu"
    assert farm["lat"] == Decimal("31.9578") and farm["lon"] == Decimal("77.1095")
    assert farm["channel"] == "whatsapp" and farm["waId"] == PHONE
    assert "फ़सल आलू, गाँव Kullu" in wa.texts()[-1]
    user = users.get(PHONE)
    assert user["step"] == "registered" and user["farmId"] == farm["farmId"]


def test_farms_api_never_returns_the_phone_number(aws, wa):
    from farms import list_farms  # the website's GET /farms
    sign_up(wa)
    listed = list_farms.handler({})
    assert listed["statusCode"] == 200 and "potato" in listed["body"]
    assert PHONE not in listed["body"]


def test_text_before_location_asks_for_location_again(aws, wa):
    begin(wa)
    assert flow.handle(text_msg("aloo", "m2"), now=NOW) == "asked_location"
    assert wa.texts()[-1].startswith("पहले अपने खेत की लोकेशन")


def test_location_outside_india_is_refused(aws, wa):
    begin(wa)
    assert flow.handle(location_msg("m2", lat=51.5, lon=-0.12), now=NOW) == "outside_india"
    assert users.get(PHONE)["step"] == "awaiting_location"


def test_unknown_crop_echoes_what_was_heard(aws, wa):
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    assert flow.handle(text_msg("kuch nahi pata", "m3"), now=NOW) == "crop_not_understood"
    assert "हमने सुना: \"kuch nahi pata\"" in wa.texts()[-1]
    assert aws[0].Table("Farms").scan()["Items"] == []


def test_duplicate_delivery_is_ignored(aws, wa):
    begin(wa)
    before = len(wa.sent)
    assert flow.handle(tap_msg("m1", "lang:hi", "hi"), now=NOW) == "duplicate"
    assert len(wa.sent) == before


def test_stop_and_start(aws, wa):
    sign_up(wa)
    assert flow.handle(text_msg("STOP", "m4"), now=NOW) == "stopped"
    assert users.get(PHONE)["optedOut"] is True
    assert flow.handle(text_msg("start", "m5"), now=NOW) == "restarted"
    assert users.get(PHONE)["optedOut"] is False


def test_new_location_after_sign_up_moves_the_farm(aws, wa):
    sign_up(wa)
    assert flow.handle(location_msg("m4", lat=30.8, lon=75.2), now=NOW) == "location_updated"
    farm = aws[0].Table("Farms").scan()["Items"][0]
    assert farm["lat"] == Decimal("30.8")


# --- voice note -> Transcribe -> finished sign-up ---------------------------------------

def test_voice_note_starts_a_hindi_transcription_job(aws, wa):
    _, s3 = aws
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    assert flow.handle(voice_msg("m3"), now=NOW) == "transcribing"
    job = wa.transcribe.started[0]
    assert job["LanguageCode"] == "hi-IN" and job["MediaFormat"] == "ogg"
    assert job["TranscriptionJobName"].startswith(f"hk-{PHONE}-")
    assert job["OutputKey"] == f"transcripts/{job['TranscriptionJobName']}.json"
    key = job["Media"]["MediaFileUri"].split(f"s3://{BUCKET}/")[1]
    assert s3.get_object(Bucket=BUCKET, Key=key)["Body"].read() == b"OggS-fake-voice"
    assert users.get(PHONE)["pendingJob"] == job["TranscriptionJobName"]


def _finish_job(s3, job, transcript, status="COMPLETED"):
    if transcript is not None:
        s3.put_object(Bucket=BUCKET, Key=f"transcripts/{job}.json",
                      Body=json.dumps({"results": {"transcripts": [{"transcript": transcript}]}}))
    return transcribed.handler({"source": "aws.transcribe", "detail": {
        "TranscriptionJobName": job, "TranscriptionJobStatus": status}})


def test_finished_transcript_registers_the_farm_and_deletes_the_recording(aws, wa):
    ddb, s3 = aws
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    flow.handle(voice_msg("m3"), now=NOW)
    job = wa.transcribe.started[0]["TranscriptionJobName"]

    assert _finish_job(s3, job, "मेरी फ़सल आलू है, गाँव कुल्लू") == {"status": "registered"}
    farm = ddb.Table("Farms").scan()["Items"][0]
    assert farm["crop"] == "potato" and farm["village"] == "कुल्लू"
    assert "फ़सल आलू, गाँव कुल्लू" in wa.texts()[-1]
    assert s3.list_objects_v2(Bucket=BUCKET).get("KeyCount", 0) == 0  # voice note and transcript gone
    assert wa.transcribe.deleted == [job]
    assert users.get(PHONE)["pendingJob"] == ""


def test_failed_transcription_asks_again(aws, wa):
    _, s3 = aws
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    flow.handle(voice_msg("m3"), now=NOW)
    job = wa.transcribe.started[0]["TranscriptionJobName"]
    assert _finish_job(s3, job, None, status="FAILED") == {"status": "voice_failed"}
    assert wa.texts()[-1].startswith("माफ़ कीजिए")
    assert aws[0].Table("Farms").scan()["Items"] == []


def test_other_and_stale_jobs_are_ignored(aws, wa):
    assert transcribed.handler({"detail": {"TranscriptionJobName": "someone-elses-job"}}) == {"status": "ignored"}
    begin(wa)
    assert _finish_job(aws[1], f"hk-{PHONE}-1", "आलू") == {"status": "stale"}
    assert aws[0].Table("Farms").scan()["Items"] == []


# --- webhook -------------------------------------------------------------------------------

def _get(params):
    return webhook.handler({"requestContext": {"http": {"method": "GET"}}, "queryStringParameters": params})


def _post(body, secret=SECRETS["app-secret"], b64=False):
    raw = json.dumps(body).encode()
    sig = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return webhook.handler({
        "requestContext": {"http": {"method": "POST"}},
        "headers": {"X-Hub-Signature-256": sig},
        "body": base64.b64encode(raw).decode() if b64 else raw.decode(),
        "isBase64Encoded": b64,
    })


def test_webhook_verification(aws, wa):
    ok = _get({"hub.mode": "subscribe", "hub.verify_token": "test-verify", "hub.challenge": "12345"})
    assert ok["statusCode"] == 200 and ok["body"] == "12345"
    assert _get({"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "1"})["statusCode"] == 403


def test_webhook_rejects_bad_signature_and_handles_good_one(aws, wa):
    body = {"entry": [{"changes": [{"field": "messages", "value": {
        "contacts": [{"wa_id": PHONE, "profile": {"name": "Ramesh"}}],
        "messages": [{"from": PHONE, "id": "w1", "type": "text", "text": {"body": "hi"}}]}}]}]}
    assert _post(body, secret="forged")["statusCode"] == 401
    assert wa.sent == []
    assert _post(body, b64=True)["statusCode"] == 200
    assert wa.sent[-1][0] == "list" and ("lang:ta", "தமிழ்") in wa.sent[-1][4]  # the language list


FAILED_STATUS = {"entry": [{"changes": [{"field": "messages", "value": {"statuses": [
    {"id": "wamid.ok", "status": "delivered", "recipient_id": PHONE},
    {"id": "wamid.bad", "status": "failed", "recipient_id": PHONE, "errors": [
        {"code": 131049, "title": "This message was not delivered to maintain healthy ecosystem engagement.",
         "message": "short message", "error_data": {"details": "Meta chose not to deliver."}}]},
]}}]}]}


def test_parse_reads_delivery_reports_without_the_phone_number():
    st = parse.status_updates(FAILED_STATUS)
    assert [s["status"] for s in st] == ["delivered", "failed"]
    assert st[0]["errors"] == []
    assert st[1]["errors"] == [{"code": 131049,
                                "title": "This message was not delivered to maintain healthy ecosystem engagement.",
                                "details": "Meta chose not to deliver."}]
    assert PHONE not in json.dumps(st)
    assert parse.incoming_messages(FAILED_STATUS) == []


def test_webhook_logs_delivery_errors_but_never_the_phone_number(aws, wa, caplog):
    caplog.set_level("INFO")
    assert _post(FAILED_STATUS)["statusCode"] == 200
    assert "id=wamid.ok status=delivered" in caplog.text
    assert "id=wamid.bad status=failed error=131049" in caplog.text
    assert "Meta chose not to deliver." in caplog.text
    assert PHONE not in caplog.text
    assert wa.sent == []


def test_each_send_logs_the_message_id_meta_returned(monkeypatch, caplog):
    caplog.set_level("INFO")
    monkeypatch.setattr(graph, "_post_json", lambda path, payload: {"messages": [{"id": "wamid.x"}]})
    monkeypatch.setattr(config, "phone_number_id", lambda: "123")
    assert graph.send_text(PHONE, "namaste") == "wamid.x"
    assert "whatsapp sent type=text id=wamid.x" in caplog.text
    assert PHONE not in caplog.text


def test_webhook_does_nothing_when_whatsapp_is_not_configured(aws, wa, monkeypatch):
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "")
    body = {"entry": [{"changes": [{"field": "messages", "value": {
        "messages": [{"from": PHONE, "id": "w1", "type": "text", "text": {"body": "hi"}}]}}]}]}
    assert _post(body)["statusCode"] == 200
    assert wa.sent == []


# --- evening alert on WhatsApp ----------------------------------------------------------------

def _alert_farm(farm_id, level="severe", audio_key=""):
    return {"farmId": farm_id, "name": "Ramesh", "village": "Kullu", "crop": "potato",
            "date": "2026-12-18", "minTempC": -1.5, "level": level, "source": "open-meteo",
            "textHi": ["आज रात खेत में हल्की सिंचाई करें।", "पौधों को पुआल से ढकें।"],
            "audioKey": audio_key}


def _registered_farm_id(wa):
    sign_up(wa)
    return users.get(PHONE)["farmId"]


def test_notify_sends_text_and_kajal_voice_note_inside_the_window(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    out = notify_whatsapp.handler(_alert_farm(farm_id))
    assert out["whatsapp"] == "sent" and out["farmId"] == farm_id
    assert PHONE not in json.dumps(out)  # the number stays out of Step Functions history
    kind, to, text = wa.sent[-2]
    assert kind == "text" and "⚠️ पाले की चेतावनी" in text and "-1.5°C" in text
    assert wa.sent[-1][0] == "audio" and wa.sent[-1][3] is True  # a real voice note
    assert wa.uploads[-1][0] == "audio/ogg"
    assert wa.polly.calls[-1]["OutputFormat"] == "ogg_opus" and wa.polly.calls[-1]["VoiceId"] == "Kajal"
    assert users.get(PHONE)["lastAlertStatus"] == "sent"


def test_notify_falls_back_to_the_saved_mp3_when_the_voice_note_fails(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    aws[1].put_object(Bucket=BUCKET, Key=f"audio/{farm_id}.mp3", Body=b"ID3-mp3")
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    wa.fail_upload_mime.add("audio/ogg")
    out = notify_whatsapp.handler(_alert_farm(farm_id, audio_key=f"audio/{farm_id}.mp3"))
    assert out["whatsapp"] == "sent"
    assert wa.uploads[-1][:2] == ("audio/mpeg", "himrakshak-alert.mp3")
    assert wa.sent[-1][3] is False


def test_notify_sends_text_only_when_no_audio_is_possible(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    monkeypatch.setattr(deliver, "_polly", FakePolly(fail=True))
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "sent_text_only"
    assert wa.sent[-1][0] == "text"


def test_notify_sends_nothing_free_form_outside_the_window(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    before = len(wa.sent)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 30 * 3600)
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "outside_window"
    assert len(wa.sent) == before


def test_notify_uses_the_approved_template_outside_the_window_when_set(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setenv("WHATSAPP_ALERT_TEMPLATE", "frost_alert")
    monkeypatch.setattr(users.time, "time", lambda: NOW + 30 * 3600)
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "template"
    assert wa.sent[-1] == ("template", PHONE, "frost_alert", "hi", ["Ramesh", "कुल्लू", "-1.5"])


def test_notify_skips_web_farms_and_opted_out_farmers(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    aws[0].Table("Farms").put_item(Item={"farmId": "web-farm", "name": "Web", "crop": "potato"})
    assert notify_whatsapp.handler(_alert_farm("web-farm"))["whatsapp"] == "skipped"
    flow.handle(text_msg("stop", "m9"), now=NOW)
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "opted_out"


def _safe_farm(farm_id):
    return {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7,
            "textHi": ["आज रात पाले का खतरा नहीं है।"], "audioKey": None}


def test_notify_tells_the_farmer_a_safe_night_is_safe_with_text_and_voice(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    out = notify_whatsapp.handler(_safe_farm(farm_id))
    assert out["whatsapp"] == "sent" and out["level"] == "safe"
    kind, _, text = wa.sent[-2]
    assert kind == "text" and text.startswith("✅ आज रात पाले का खतरा नहीं है।")
    assert "9.7" in text and "Ramesh" in text and "⚠️" not in text
    assert wa.sent[-1][0] == "audio" and wa.sent[-1][3] is True  # Kajal's voice note
    assert "9.7" in wa.polly.calls[-1]["Text"] and "खतरा नहीं" in wa.polly.calls[-1]["Text"]
    assert users.get(PHONE)["lastAlertStatus"] == "sent"


def test_safe_night_note_goes_as_text_only_when_no_voice_can_be_made(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    monkeypatch.setattr(deliver, "_polly", FakePolly(fail=True))
    assert notify_whatsapp.handler(_safe_farm(farm_id))["whatsapp"] == "sent_text_only"
    assert wa.sent[-1][0] == "text"


def test_safe_night_note_is_not_sent_outside_the_window_even_with_a_template(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    before = len(wa.sent)
    monkeypatch.setenv("WHATSAPP_ALERT_TEMPLATE", "frost_alert")
    monkeypatch.setattr(users.time, "time", lambda: NOW + 30 * 3600)
    assert notify_whatsapp.handler(_safe_farm(farm_id))["whatsapp"] == "outside_window"
    assert len(wa.sent) == before


def test_notify_never_fails_the_pipeline(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)

    def broken(*a, **k):
        raise graph.GraphError("Meta is down")
    monkeypatch.setattr(graph, "send_text", broken)
    out = notify_whatsapp.handler(_alert_farm(farm_id))
    assert out["whatsapp"] == "failed" and out["level"] == "severe"


def test_notify_reports_not_configured_without_meta_settings(aws, wa, monkeypatch):
    farm_id = _registered_farm_id(wa)
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "")
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "not_configured"


def test_writing_again_resends_todays_alert(aws, wa):
    farm_id = _registered_farm_id(wa)
    from alerts.forecast import IST
    from datetime import datetime
    today = datetime.fromtimestamp(NOW, IST).date().isoformat()
    aws[0].Table("Alerts").put_item(Item={
        "farmId": farm_id, "date": today, "minTempC": Decimal("-1.5"), "level": "severe",
        "textHi": ["पौधों को ढकें।"], "audioKey": "", "source": "open-meteo"})
    assert flow.handle(text_msg("kya haal hai", "m4"), now=NOW) == "alert_sent"
    assert "⚠️ पाले की चेतावनी" in wa.texts()[-1]


def test_writing_again_without_an_alert_gets_a_status_line(aws, wa):
    _registered_farm_id(wa)
    assert flow.handle(text_msg("hello", "m4"), now=NOW) == "status"
    assert wa.texts()[-1].startswith("आपका खेत जुड़ा हुआ है")


# --- secrets ------------------------------------------------------------------------------------

def test_secrets_come_from_ssm_securestring(monkeypatch):
    with mock_aws():
        ssm = boto3.client("ssm", region_name="ap-south-1")
        for name, value in SECRETS.items():
            ssm.put_parameter(Name=f"/himrakshak/whatsapp/{name}", Value=value, Type="SecureString")
        monkeypatch.setattr(config, "_ssm", ssm)
        monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "1551703414696517")
        config.reset_cache()
        assert config.secret("access-token") == "test-token"
        assert config.secret("verify-token") == "test-verify"
        assert config.enabled()
        config.reset_cache()


def test_missing_secrets_turn_whatsapp_off_quietly(monkeypatch):
    with mock_aws():
        monkeypatch.setattr(config, "_ssm", boto3.client("ssm", region_name="ap-south-1"))
        monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "1551703414696517")
        config.reset_cache()
        assert config.secret("access-token") == ""
        assert not config.enabled()
        config.reset_cache()


# --- one-tap location button ------------------------------------------------------------

def test_welcome_comes_with_the_one_tap_location_button(aws, wa):
    assert begin(wa) == "language_set"
    kind, to, body = wa.sent[-1]
    assert kind == "location_request" and to == PHONE
    assert "नमस्ते Ramesh जी" in body and "नीचे का बटन" in body
    assert "📎" not in body  # nothing to read about menus when there is a button


def test_asking_again_and_outside_india_also_use_the_button(aws, wa):
    begin(wa)
    flow.handle(text_msg("aloo", "m2"), now=NOW)
    assert wa.sent[-1][0] == "location_request"
    flow.handle(location_msg("m3", lat=51.5, lon=-0.12), now=NOW)
    assert wa.sent[-1][0] == "location_request" and "भारत के बाहर" in wa.sent[-1][2]


def test_location_button_falls_back_to_text_when_whatsapp_refuses_it(aws, wa):
    wa.fail_interactive.add("location")
    assert begin(wa) == "language_set"
    assert wa.kinds() == ["audio", "text"]  # the voice note, then the old text
    assert "📎 दबाएँ → Location" in wa.texts()[-1]


def test_location_request_payload_matches_the_cloud_api(monkeypatch):
    sent = {}
    monkeypatch.setattr(graph, "_post_json", lambda path, payload: sent.update(payload) or {"messages": [{"id": "x"}]})
    monkeypatch.setattr(config, "phone_number_id", lambda: "123")
    assert graph.send_location_request(PHONE, "खेत की लोकेशन") == "x"
    assert sent["type"] == "interactive"
    assert sent["interactive"] == {"type": "location_request_message", "body": {"text": "खेत की लोकेशन"},
                                   "action": {"name": "send_location"}}


# --- crop picture buttons ---------------------------------------------------------------

def test_parse_reads_button_and_list_taps():
    payload = {"entry": [{"changes": [{"field": "messages", "value": {"messages": [
        {"from": PHONE, "id": "a", "type": "interactive",
         "interactive": {"type": "button_reply", "button_reply": {"id": "crop:wheat", "title": "🌾 गेहूँ"}}},
        {"from": PHONE, "id": "b", "type": "interactive",
         "interactive": {"type": "list_reply", "list_reply": {"id": "crop:peas", "title": "मटर"}}},
    ]}}]}]}
    msgs = parse.incoming_messages(payload)
    assert [(m["type"], m["choice"], m["text"]) for m in msgs] == [
        ("interactive", "crop:wheat", "🌾 गेहूँ"), ("interactive", "crop:peas", "मटर")]


def test_location_is_followed_by_a_picture_card_per_crop_and_a_list(aws, wa):
    begin(wa)
    assert flow.handle(location_msg("m2"), now=NOW) == "asked_crop"
    cards = [s for s in wa.sent if s[0] == "buttons"]
    assert [c[3][0][0] for c in cards] == ["crop:wheat", "crop:potato", "crop:mustard", "crop:chickpea",
                                           "crop:peas", "crop:tomato", "crop:vegetables"]
    assert all(c[4] for c in cards)  # every card has its picture
    assert all(len(c[3]) == 1 and len(c[3][0][1]) <= 20 for c in cards)
    assert [u[0] for u in wa.uploads if u[0] != "audio/ogg"] == ["image/jpeg"] * 7
    other = [s for s in wa.sent if s[0] == "list"][0]
    assert len(other[4]) <= 10 and all(len(title) <= 24 for _, title in other[4])
    assert ("crop:lentil", "मसूर") in other[4]
    assert [r[0] for r in other[4][-2:]] == ["crop:more", "crop:other"]
    assert "तस्वीर" in wa.texts()[-1]


def test_more_crops_row_opens_the_fruit_list_and_a_fruit_tap_saves_the_farm(aws, wa):
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    assert flow.handle(tap_msg("m3", "crop:more", "फल और बाक़ी फ़सलें"), now=NOW) == "asked_more_crops"
    fruit = [s for s in wa.sent if s[0] == "list"][-1]
    assert [r[0] for r in fruit[4]] == ["crop:banana", "crop:papaya", "crop:mango", "crop:guava",
                                        "crop:citrus", "crop:apple", "crop:rajma", "crop:spinach",
                                        "crop:other"]
    assert len(fruit[4]) <= 10 and all(len(t) <= 24 for _, t in fruit[4])
    assert flow.handle(tap_msg("m4", "crop:papaya", "पपीता"), now=NOW) == "registered"
    assert aws[0].Table("Farms").scan()["Items"][0]["crop"] == "papaya"
    assert "पपीता" in wa.texts()[-1]


def test_more_crops_row_falls_back_to_asking_the_name(aws, wa):
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    wa.fail_interactive.add("list")
    assert flow.handle(tap_msg("m3", "crop:more", "फल"), now=NOW) == "asked_more_crops"
    assert "लिखकर" in wa.texts()[-1]


def test_at_least_fifteen_winter_crops_can_be_picked_by_tapping():
    tappable = pictures.all_crops()
    assert len(set(tappable)) == len(tappable) >= 15
    assert all(c in crops.CROP_WORDS and c in crops.CROP_HI for c in tappable)
    for fruit in ("banana", "papaya", "mango", "guava", "citrus", "apple"):
        assert fruit in tappable


def test_pictures_are_uploaded_once_and_reused(aws, wa):
    pictures.send_crop_cards(PHONE)
    pictures.send_crop_cards(PHONE)
    assert len(wa.uploads) == 7


def test_tapping_a_crop_picture_saves_the_farm(aws, wa):
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    assert flow.handle(tap_msg("m3", "crop:mustard", "🌼 सरसों"), now=NOW) == "registered"
    farm = aws[0].Table("Farms").scan()["Items"][0]
    assert farm["crop"] == "mustard" and farm["village"] == "Kullu"
    assert "फ़सल सरसों" in wa.texts()[-1]


def test_tapping_a_list_row_after_sign_up_changes_the_crop(aws, wa):
    sign_up(wa)
    assert flow.handle(tap_msg("m4", "crop:chickpea", "चना"), now=NOW) == "registered"
    assert aws[0].Table("Farms").scan()["Items"][0]["crop"] == "chickpea"


def test_a_crop_tap_before_the_location_asks_for_the_location(aws, wa):
    begin(wa)
    assert flow.handle(tap_msg("m2", "crop:wheat", "🌾 गेहूँ"), now=NOW) == "asked_location"
    assert aws[0].Table("Farms").scan()["Items"] == []


def test_unknown_choice_ids_are_not_trusted(aws, wa):
    assert pictures.crop_from_choice("crop:wheat") == "wheat"
    assert pictures.crop_from_choice("crop:<script>") is None
    assert pictures.crop_from_choice("wheat") is None
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    assert flow.handle(tap_msg("m3", "crop:rice", "x"), now=NOW) == "crop_not_understood"


def test_cards_go_without_pictures_when_upload_fails(aws, wa):
    wa.fail_upload_mime.add("image/jpeg")
    assert pictures.send_crop_cards(PHONE) == 8
    assert all(s[4] is None for s in wa.sent if s[0] == "buttons")


def test_text_question_when_no_card_can_be_sent(aws, wa):
    begin(wa)
    wa.fail_interactive.update({"buttons", "list"})
    assert flow.handle(location_msg("m2"), now=NOW) == "asked_crop"
    assert "माइक 🎤" in wa.texts()[-1]
    assert flow.handle(text_msg("gehun", "m3"), now=NOW) == "registered"


def test_button_and_list_payloads_match_the_cloud_api(monkeypatch):
    sent = []
    monkeypatch.setattr(graph, "_post_json", lambda path, payload: sent.append(payload) or {"messages": [{"id": "x"}]})
    monkeypatch.setattr(config, "phone_number_id", lambda: "123")
    graph.send_buttons(PHONE, "आलू", [("crop:potato", "🥔 आलू")], image_id="media-9")
    graph.send_list(PHONE, "और फ़सलें", "दूसरी फ़सल",
                    [("फ़सलें", [("crop:peas", "मटर")]), ("और", [("crop:more", "फल", "केला, आम")])])
    buttons, lst = sent[0]["interactive"], sent[1]["interactive"]
    assert buttons == {"type": "button", "body": {"text": "आलू"},
                       "header": {"type": "image", "image": {"id": "media-9"}},
                       "action": {"buttons": [{"type": "reply", "reply": {"id": "crop:potato", "title": "🥔 आलू"}}]}}
    assert lst == {"type": "list", "body": {"text": "और फ़सलें"},
                   "action": {"button": "दूसरी फ़सल",
                              "sections": [{"title": "फ़सलें", "rows": [{"id": "crop:peas", "title": "मटर"}]},
                                           {"title": "और", "rows": [{"id": "crop:more", "title": "फल",
                                                                     "description": "केला, आम"}]}]}}


def test_a_list_never_carries_more_than_ten_rows(monkeypatch):
    sent = []
    monkeypatch.setattr(graph, "_post_json", lambda path, payload: sent.append(payload) or {"messages": [{"id": "x"}]})
    monkeypatch.setattr(config, "phone_number_id", lambda: "123")
    rows = [(f"crop:{i}", str(i)) for i in range(8)]
    graph.send_list(PHONE, "b", "x", [("a", rows), ("b", rows)])
    sections = sent[0]["interactive"]["action"]["sections"]
    assert sum(len(s["rows"]) for s in sections) == 10


def test_every_picture_card_has_a_picture_file_and_a_known_crop():
    for crop, title, _ in pictures.CARDS:
        assert crop in crops.CROP_WORDS and len(title) <= 20
        assert (pictures.IMAGES / f"{crop}.jpg").read_bytes()[:3] == b"\xff\xd8\xff"  # JPEG
    # WhatsApp's row limit: crops plus the "fruit and more" and "other" rows
    assert sum(len(cs) for _, cs in pictures.MORE_LIST) + 2 <= 10
    assert sum(len(cs) for _, cs in pictures.FRUIT_LIST) + 1 <= 10


def test_other_crop_row_asks_for_the_name(aws, wa):
    begin(wa)
    flow.handle(location_msg("m2"), now=NOW)
    assert flow.handle(tap_msg("m3", "crop:other", "कोई और फ़सल"), now=NOW) == "asked_other_crop"
    assert flow.handle(text_msg("ganna", "m4"), now=NOW) == "registered"
    assert aws[0].Table("Farms").scan()["Items"][0]["crop"] == "sugarcane"
