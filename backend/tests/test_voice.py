import boto3
import pytest
from moto import mock_aws

from alerts import voice

FARM = {"farmId": "f1", "name": "Gurpreet", "village": "Moga", "crop": "potato",
        "date": "2026-12-17", "minTempC": -1.5, "level": "severe",
        "textHi": ["एक।", "दो।", "तीन।"], "source": "bedrock"}


class FakePolly:
    def __init__(self):
        self.calls = []

    def synthesize_speech(self, **kwargs):
        self.calls.append(kwargs)

        class Body:
            def read(self): return b"ID3fake-mp3-bytes"
        return {"AudioStream": Body()}


@pytest.mark.parametrize("temp, spoken", [
    (-1, "माइनस एक"), (-1.5, "माइनस एक दशमलव पाँच"), (0, "शून्य"),
    (1.5, "एक दशमलव पाँच"), (2, "दो"), (23, "तेईस"), (4.04, "चार"), (-0.3, "माइनस शून्य दशमलव तीन"),
])
def test_temperature_to_hindi(temp, spoken):
    assert voice.temperature_to_hindi(temp) == spoken


def test_narration_matches_spec_and_transliterates_known_village():
    text = voice.build_narration(FARM)
    assert text.splitlines() == [
        "नमस्ते Gurpreet जी।",
        "आज रात मोगा में तापमान माइनस एक दशमलव पाँच डिग्री तक गिर सकता है।",
        "एक।", "दो।", "तीन।",
    ]


def test_unknown_village_passed_through_and_control_chars_removed():
    farm = {**FARM, "village": "Bhai\nRupa <x>", "name": "A\x00B"}
    text = voice.build_narration(farm)
    assert "Bhai Rupa x" in text and "<" not in text and "\x00" not in text


def test_safe_farm_skips_polly_and_s3(monkeypatch):
    fake = FakePolly()
    monkeypatch.setattr(voice, "_polly", fake)
    out = voice.handler({**FARM, "level": "safe", "minTempC": 6})
    assert out["audioKey"] == "" and fake.calls == []


@mock_aws
def test_severe_farm_generates_and_stores_mp3(monkeypatch):
    s3 = boto3.client("s3", region_name="ap-south-1")
    s3.create_bucket(Bucket="himrakshak-audio-123456789012",
                     CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
    fake = FakePolly()
    monkeypatch.setattr(voice, "_polly", fake)
    monkeypatch.setattr(voice, "_s3", None)

    out = voice.handler(FARM)

    assert out["audioKey"] == "audio/f1/2026-12-17.mp3"
    call = fake.calls[0]
    assert (call["Engine"], call["VoiceId"], call["LanguageCode"], call["OutputFormat"]) == \
           ("neural", "Kajal", "hi-IN", "mp3")
    obj = s3.get_object(Bucket="himrakshak-audio-123456789012", Key=out["audioKey"])
    assert obj["Body"].read() == b"ID3fake-mp3-bytes" and obj["ContentType"] == "audio/mpeg"
