"""Regional languages: the language list, the translation files, Sarvam voice and the Hindi fallback.

Reuses the WhatsApp fakes from test_whatsapp.py. Sarvam is replaced by a fake
too, so nothing here calls Sarvam, Meta or AWS.
"""
import base64
import json
import re
import types

import pytest

from alerts import crop_advice, notify_whatsapp
from whatsapp import crops, deliver, flow, i18n, pictures, sarvam, spoken, texts, users
from test_whatsapp import (NOW, PHONE, _alert_farm, aws, location_msg, tap_msg,  # noqa: F401
                           text_msg, wa)

REGIONAL = ["bn", "mr", "te", "ta", "gu", "kn", "pa", "or"]


@pytest.fixture
def speech(monkeypatch):
    """Sarvam answers with an MP3."""
    calls = []

    def fake_tts(text, lang):
        calls.append((lang, text))
        if speech.fail:
            raise sarvam.SarvamError("down")
        return b"ID3-fake-mp3"

    speech.fail = False
    monkeypatch.setattr(sarvam, "tts", fake_tts)
    speech.calls = calls
    return speech


def pick(wa, lang):
    assert flow.handle(text_msg("hi", "m0"), now=NOW) == "asked_language"
    return flow.handle(tap_msg("m1", f"lang:{lang}", lang), now=NOW)


# --- translation files ------------------------------------------------------------

def test_every_language_has_a_file_and_the_list_fits_whatsapp():
    assert i18n.file_codes() == sorted(i18n.CODES)
    assert len(i18n.LANGUAGES) <= 10  # one WhatsApp list
    for code, own, english in i18n.LANGUAGES:
        assert i18n.t(code, "language_name") == own and len(own) <= 24 and len(english) <= 72


@pytest.mark.parametrize("lang", i18n.CODES)
def test_each_file_has_every_hindi_key_with_the_same_placeholders(lang):
    hi, other = i18n._load("hi"), i18n._load(lang)
    for part in ("ui", "crops", "advice"):
        assert set(other[part]) == set(hi[part]), part
        for key, text in hi[part].items():
            assert i18n.placeholders(other[part][key]) == i18n.placeholders(text), (part, key)
            assert other[part][key].strip()


@pytest.mark.parametrize("lang", i18n.CODES)
def test_buttons_rows_and_card_titles_fit_whatsapps_limits(lang):
    for key in ("more_button", "fruit_button"):
        assert len(i18n.t(lang, key)) <= 20
    for key in ("sec_vegetables", "sec_pulses", "sec_fruit", "sec_more", "row_more", "row_other"):
        assert len(i18n.t(lang, key)) <= 24
    for crop in pictures.all_crops():
        assert len(i18n.crop_name(lang, crop)) <= 24
    for crop, title_hi, text_hi in pictures.CARDS:
        title, text = pictures.card(crop, title_hi, text_hi, lang)
        assert 0 < len(title) <= 20 and text


def test_hindi_file_matches_what_farmers_saw_before():
    assert texts.registered("आलू", "Moga") == (
        "धन्यवाद! आपका खेत जुड़ गया: फ़सल आलू, गाँव Moga।\n"
        "हर शाम 6 बजे हम आज रात का मौसम देखेंगे। पाले का खतरा हुआ तो आपको आवाज़ में सलाह भेजेंगे।\n"
        "फ़सल बदलनी हो तो नई वॉइस नोट भेजें। अलर्ट बंद करने के लिए STOP लिखें।")
    for crop, name in crops.CROP_HI.items():
        assert i18n.crop_name("hi", crop) == name


@pytest.mark.parametrize("lang", i18n.CODES)
def test_crop_advice_exists_for_every_covered_crop_in_every_language(lang):
    for crop in crop_advice.covered_crops():
        for level in ("risk", "severe"):
            lines = crop_advice.lines_for(crop, level, lang)
            assert len(lines) == 3 and all(line and "{" not in line for line in lines)
    for level in ("risk", "severe", "safe"):
        assert crop_advice.fallback_lines(level, lang)


def test_hindi_advice_is_unchanged_by_the_translation_layer():
    assert crop_advice.lines_for("potato", "severe")[0] == "आज शाम आलू की नालियों में हल्का पानी ज़रूर लगाएँ।"
    assert crop_advice.lines_for("potato", "severe", "ta")[0].startswith("இன்று மாலை உருளைக்கிழங்கு")


@pytest.mark.parametrize("word, crop", [
    ("உருளைக்கிழங்கு", "potato"), ("ਕਣਕ", "wheat"), ("মসুর ডাল", "lentil"), ("ఆవాలు", "mustard"),
    ("ಬಾಳೆ", "banana"), ("ଆଳୁ", "potato"), ("ઘઉં", "wheat"), ("बटाटा", "potato"), ("aloo", "potato"),
])
def test_crop_names_typed_in_regional_scripts_are_understood(word, crop):
    assert crops.find_crop(word) == crop


def test_regional_names_never_override_a_hindi_word():
    for canon, words in crops.CROP_WORDS.items():
        for word in words:
            assert crops.find_crop(word) in (canon, None) or " " in word


# --- sign-up -------------------------------------------------------------------------

def test_first_message_gets_the_language_list_with_each_name_in_its_own_script(aws, wa):
    assert flow.handle(text_msg("hi", "m0"), now=NOW) == "asked_language"
    assert [s[0] for s in wa.sent] == ["audio", "list"]
    _, _, body, button, rows, sections = wa.sent[-1]
    assert "Choose your language" in body and len(button) <= 20
    assert rows == [(f"lang:{c}", own) for c, own, _ in i18n.LANGUAGES]
    assert wa.polly.calls[-1]["Text"] == i18n.SPOKEN_CHOOSE  # spoken in Hindi


def test_tapping_a_language_stores_it_and_the_welcome_comes_in_that_language(aws, wa, speech):
    assert pick(wa, "ta") == "language_set"
    assert users.get(PHONE)["lang"] == "ta"
    assert wa.sent[-1][0] == "location_request" and wa.sent[-1][2].startswith("வணக்கம் Ramesh!")
    assert wa.sent[-2][0] == "audio" and wa.sent[-2][3] is False  # Sarvam MP3, sent as audio
    assert wa.uploads[-1][0] == "audio/mpeg"
    assert speech.calls[-1] == ("ta", i18n.t("ta", "spoken_welcome"))


def test_the_whole_sign_up_runs_in_the_chosen_language(aws, wa, speech):
    pick(wa, "pa")
    assert flow.handle(location_msg("m2"), now=NOW) == "asked_crop"
    cards = [s for s in wa.sent if s[0] == "buttons"]
    assert cards[0][2] == "ਕਣਕ (Wheat)" and cards[0][3] == [("crop:wheat", "🌾 ਕਣਕ")]
    crop_list = [s for s in wa.sent if s[0] == "list"][-1]
    assert crop_list[3] == i18n.t("pa", "more_button") and crop_list[5][0] == i18n.t("pa", "sec_vegetables")
    assert flow.handle(tap_msg("m3", "crop:mustard", "ਸਰ੍ਹੋਂ"), now=NOW) == "registered"
    assert wa.texts()[-1].startswith("ਧੰਨਵਾਦ! ਤੁਹਾਡਾ ਖੇਤ ਜੁੜ ਗਿਆ: ਫ਼ਸਲ ਸਰ੍ਹੋਂ")
    assert speech.calls[-1][0] == "pa" and "ਸਰ੍ਹੋਂ" in speech.calls[-1][1]


def test_english_is_spoken_by_polly_in_indian_english(aws, wa):
    pick(wa, "en")
    assert wa.sent[-1][2].startswith("Hello Ramesh! I am Himrakshak.")
    assert wa.polly.calls[-1]["LanguageCode"] == "en-IN" and wa.sent[-2][3] is True


def test_when_sarvam_fails_the_text_stays_and_the_voice_comes_in_hindi(aws, wa, speech):
    speech.fail = True
    pick(wa, "bn")
    assert wa.sent[-1][2].startswith("নমস্কার Ramesh!")  # Bengali text
    assert wa.sent[-2][0] == "audio" and wa.sent[-2][3] is True  # Hindi voice note
    assert wa.polly.calls[-1]["Text"] == spoken.SCRIPTS["welcome"]


def test_without_a_sarvam_key_the_voice_falls_back_to_hindi(aws, wa, monkeypatch):
    sarvam.reset()
    monkeypatch.setattr(sarvam, "_api_key", lambda: "")
    pick(wa, "kn")
    assert wa.sent[-2][3] is True and wa.polly.calls[-1]["Text"] == spoken.SCRIPTS["welcome"]
    assert wa.sent[-1][2].startswith("ನಮಸ್ಕಾರ")
    sarvam.reset()


def test_skipping_the_list_goes_on_in_hindi(aws, wa):
    assert flow.handle(text_msg("hi", "m0"), now=NOW) == "asked_language"
    assert flow.handle(text_msg("hello", "m1"), now=NOW) == "asked_location"
    assert wa.texts()[-1].startswith("नमस्ते Ramesh जी!")
    assert flow.handle(location_msg("m2"), now=NOW) == "asked_crop"


def test_a_location_sent_before_choosing_is_kept(aws, wa):
    flow.handle(text_msg("hi", "m0"), now=NOW)
    assert flow.handle(location_msg("m1"), now=NOW) == "asked_crop"


def test_language_word_brings_the_list_back_and_a_new_tap_changes_it(aws, wa, speech):
    pick(wa, "hi")
    flow.handle(location_msg("m2"), now=NOW)
    flow.handle(text_msg("aloo", "m3"), now=NOW)
    assert flow.handle(text_msg("भाषा", "m4"), now=NOW) == "asked_language"
    assert wa.sent[-1][0] == "list"
    assert flow.handle(tap_msg("m5", "lang:mr", "मराठी"), now=NOW) == "language_set"
    assert wa.texts()[-1] == i18n.t("mr", "language_changed")
    assert flow.handle(text_msg("namaskar", "m6"), now=NOW) == "status"
    assert wa.texts()[-1].startswith("तुमचे शेत जोडलेले आहे (बटाटा")


def test_changing_language_while_choosing_a_crop_resends_the_cards(aws, wa, speech):
    pick(wa, "hi")
    flow.handle(location_msg("m2"), now=NOW)
    before = len([s for s in wa.sent if s[0] == "buttons"])
    flow.handle(tap_msg("m3", "lang:gu", "ગુજરાતી"), now=NOW)
    cards = [s for s in wa.sent if s[0] == "buttons"][before:]
    assert cards and cards[0][2] == "ઘઉં (Wheat)"


def test_unknown_language_ids_are_not_trusted(aws, wa):
    flow.handle(text_msg("hi", "m0"), now=NOW)
    flow.handle(tap_msg("m1", "lang:xx", "x"), now=NOW)
    assert users.get(PHONE).get("lang") is None


# --- alerts -------------------------------------------------------------------------

def _registered_in(wa, lang, monkeypatch):
    pick(wa, lang)
    flow.handle(location_msg("m2"), now=NOW)
    flow.handle(text_msg("aloo", "m3"), now=NOW)
    monkeypatch.setattr(users.time, "time", lambda: NOW + 3600)
    return users.get(PHONE)["farmId"]


def test_alert_comes_in_the_farmers_language_with_crop_advice_and_voice(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "te", monkeypatch)
    out = notify_whatsapp.handler(_alert_farm(farm_id))
    assert out["whatsapp"] == "sent"
    text = wa.sent[-2][2]
    assert text.startswith("⚠️ మంచు హెచ్చరిక") and "-1.5°C" in text and "Kulluలో" in text
    for line in crop_advice.lines_for("potato", "severe", "te"):
        assert f"• {line}" in text
    assert wa.sent[-1][0] == "audio" and wa.sent[-1][3] is False
    assert speech.calls[-1][0] == "te" and "బంగాళదుంప" in speech.calls[-1][1]


def test_alert_voice_falls_back_to_the_hindi_note_when_sarvam_fails(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "or", monkeypatch)
    speech.fail = True
    assert notify_whatsapp.handler(_alert_farm(farm_id))["whatsapp"] == "sent"
    assert wa.sent[-2][2].startswith("⚠️ ହିମ ସତର୍କତା")
    assert wa.sent[-1][3] is True and wa.uploads[-1][0] == "audio/ogg"  # Kajal, in Hindi


def test_safe_night_note_comes_in_the_farmers_language_with_voice(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "te", monkeypatch)
    farm = {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7, "audioKey": None}
    assert notify_whatsapp.handler(farm)["whatsapp"] == "sent"
    safe_line = crop_advice.fallback_lines("safe", "te")[0]
    text = wa.sent[-2][2]
    assert text.startswith(f"✅ {safe_line}") and "9.7" in text and "Kulluలో" in text
    assert wa.sent[-1][0] == "audio" and wa.sent[-1][3] is False  # Sarvam MP3
    assert speech.calls[-1][0] == "te" and safe_line in speech.calls[-1][1]


def test_safe_night_voice_falls_back_to_hindi_when_sarvam_fails(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "pa", monkeypatch)
    speech.fail = True
    farm = {**_alert_farm(farm_id, level="safe"), "minTempC": 9.7, "audioKey": None}
    assert notify_whatsapp.handler(farm)["whatsapp"] == "sent"
    assert wa.sent[-2][2].startswith("✅ " + crop_advice.fallback_lines("safe", "pa")[0])
    assert wa.sent[-1][3] is True and wa.uploads[-1][0] == "audio/ogg"  # Kajal, in Hindi


@pytest.mark.parametrize("lang", i18n.CODES)
def test_safe_night_note_is_written_in_every_language(lang):
    farm = {"name": "Ramesh", "village": "", "minTempC": 2.04}
    text = deliver.safe_text(farm, lang)
    spoken = deliver.safe_narration(farm, lang)
    safe_line = crop_advice.fallback_lines("safe", lang)[0]
    assert text.startswith(f"✅ {safe_line}\n") and "2" in text and "Ramesh" in text
    assert safe_line in spoken and "✅" not in spoken
    assert i18n.t(lang, "in_your_area") in text
    if lang != "hi":
        assert text != deliver.safe_text(farm, "hi")


def test_crops_without_an_advisory_get_the_standard_lines_in_their_language(aws, wa, speech, monkeypatch):
    farm_id = _registered_in(wa, "gu", monkeypatch)
    farm = {**_alert_farm(farm_id, level="risk"), "crop": "sugarcane"}
    notify_whatsapp.handler(farm)
    for line in crop_advice.fallback_lines("risk", "gu"):
        assert f"• {line}" in wa.sent[-2][2]


def test_hindi_farmers_still_get_the_pipelines_own_lines(aws, wa, monkeypatch):
    farm_id = _registered_in(wa, "hi", monkeypatch)
    notify_whatsapp.handler(_alert_farm(farm_id))
    assert "• आज रात खेत में हल्की सिंचाई करें।" in wa.sent[-2][2]


# --- Sarvam client ----------------------------------------------------------------

class FakeSSM:
    def __init__(self, values):
        self.values, self.asked = values, []

    def get_parameters(self, Names, WithDecryption):  # noqa: N803 - boto3 names
        self.asked.append((tuple(Names), WithDecryption))
        return {"Parameters": [{"Name": n, "Value": self.values[n]} for n in Names if n in self.values],
                "InvalidParameters": [n for n in Names if n not in self.values]}


@pytest.fixture
def client(monkeypatch):
    sarvam.reset()
    ssm = FakeSSM({"/himrakshak/sarvam/api-key": "key-1"})
    monkeypatch.setattr(sarvam, "_ssm", ssm)
    monkeypatch.delenv("SARVAM_SSM_PREFIX", raising=False)
    posts = []

    def fake_post(body, key):
        posts.append((body, key))
        return {"request_id": "r1", "audios": [base64.b64encode(b"ID3-mp3").decode()]}

    monkeypatch.setattr(sarvam, "_post", fake_post)
    yield types.SimpleNamespace(ssm=ssm, posts=posts)
    sarvam.reset()


def test_sarvam_reads_its_key_from_ssm_securestring_and_asks_for_mp3(client):
    assert sarvam.tts("வணக்கம்", "ta") == b"ID3-mp3"
    assert client.ssm.asked[0] == (("/himrakshak/sarvam/api-key",), True)
    body, key = client.posts[0]
    assert key == "key-1"
    assert body == {"text": "வணக்கம்", "language_code": "ta-IN", "model": "bulbul:v3", "speaker": "ishita",
                    "output_audio_codec": "mp3", "speech_sample_rate": 22050, "enable_preprocessing": True}


def test_sarvam_uses_od_in_for_odia_and_covers_every_regional_language(client):
    sarvam.tts("ନମସ୍କାର", "or")
    assert client.posts[-1][0]["language_code"] == "od-IN"
    for code in i18n.CODES:
        assert code in sarvam.LANGUAGE_CODES


def test_sarvam_key_is_cached(client):
    sarvam.tts("a", "ta")
    sarvam.tts("b", "te")
    assert len(client.ssm.asked) == 1


def test_sarvam_sends_the_key_in_its_header(monkeypatch):
    seen = {}

    class Response:
        def __enter__(self): return self  # noqa: E704
        def __exit__(self, *a): return False  # noqa: E704
        def read(self): return json.dumps({"audios": ["SUQz"]}).encode()  # noqa: E704

    def fake_urlopen(request, timeout):
        seen.update(url=request.full_url, headers=dict(request.header_items()), timeout=timeout)
        return Response()

    monkeypatch.setattr(sarvam.urllib.request, "urlopen", fake_urlopen)
    assert sarvam._post({"text": "x"}, "key-1") == {"audios": ["SUQz"]}
    assert seen["url"] == "https://api.sarvam.ai/text-to-speech"
    assert seen["headers"]["Api-subscription-key"] == "key-1"


def test_sarvam_without_a_key_is_not_configured(client, monkeypatch):
    sarvam.reset()
    monkeypatch.setattr(sarvam, "_ssm", FakeSSM({}))
    assert not sarvam.configured()
    with pytest.raises(sarvam.SarvamError, match="not configured"):
        sarvam.tts("x", "ta")


def test_sarvam_backs_off_after_a_failure(client, monkeypatch):
    def broken(body, key):
        raise sarvam.SarvamError("HTTP 500")

    monkeypatch.setattr(sarvam, "_post", broken)
    with pytest.raises(sarvam.SarvamError):
        sarvam.tts("x", "ta")
    with pytest.raises(sarvam.SarvamError, match="recently failed"):
        sarvam.tts("x", "ta")


def test_sarvam_answer_without_audio_is_an_error(client, monkeypatch):
    monkeypatch.setattr(sarvam, "_post", lambda body, key: {"request_id": "r", "audios": []})
    with pytest.raises(sarvam.SarvamError):
        sarvam.tts("x", "ta")


def test_translation_files_hold_no_links_or_numbers_to_call():
    for code in i18n.CODES:
        raw = json.dumps(i18n._load(code), ensure_ascii=False)
        assert not re.search(r"https?://|www\.|\+?\d{10}", raw), code
