"""Runs the real step handlers back to back (as Step Functions would, minus the
orchestration) to prove each step's output is a valid input for the next."""
import boto3
from decimal import Decimal
from moto import mock_aws

from alerts import advice, forecast, load_farms, save_alert, voice
from alerts.forecast import IST
from common import db
from datetime import datetime
import json
from pathlib import Path

EVENING = datetime(2026, 12, 17, 19, 0, tzinfo=IST)
FIX = Path(__file__).parent / "fixtures"


class FakePolly:
    def synthesize_speech(self, **kw):
        class B:
            def read(self): return b"mp3"
        return {"AudioStream": B()}


class FailingBedrock:
    def converse(self, **kw):
        raise RuntimeError("model unavailable")


@mock_aws
def test_three_farms_flow_through_all_steps(monkeypatch):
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
    s3 = boto3.client("s3", region_name="ap-south-1")
    s3.create_bucket(Bucket="himrakshak-audio-123456789012",
                     CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
    by_farm = {"cold": "forecast_minus1.json", "chilly": "forecast_1_5.json", "warm": "forecast_4.json"}
    for fid in by_farm:
        ddb.Table("Farms").put_item(Item={"farmId": fid, "name": fid, "village": "Moga", "crop": "potato",
                                          "lat": Decimal("30.8"), "lon": Decimal("75.2")})

    original = forecast.build_result
    monkeypatch.setattr(forecast, "fetch_forecast", lambda lat, lon: None)
    monkeypatch.setattr(voice, "_polly", FakePolly())
    monkeypatch.setattr(voice, "_s3", None)
    monkeypatch.setattr(advice, "_client", FailingBedrock())  # whole run on fallback lines

    farms = load_farms.handler({})["farms"]
    assert len(farms) == 3
    for farm in farms:
        data = json.loads((FIX / by_farm[farm["farmId"]]).read_text())
        step = original(farm, data, now=EVENING)
        step = advice.handler(step)
        step = voice.handler(step)
        json.dumps(step)  # every step output must be JSON-safe for Step Functions
        assert save_alert.handler(step)["status"] == "SAVED"

    farms_after = {f["farmId"]: f for f in ddb.Table("Farms").scan()["Items"]}
    assert [farms_after[k]["lastLevel"] for k in ("cold", "chilly", "warm")] == ["severe", "risk", "safe"]
    alerts = {a["farmId"]: a for a in ddb.Table("Alerts").scan()["Items"]}
    assert alerts["cold"]["audioKey"] == "audio/cold/2026-12-17.mp3" and len(alerts["cold"]["textHi"]) == 3
    assert alerts["chilly"]["source"] == "advisory"  # potato: the ICAR/IMD advisory lines
    assert alerts["chilly"]["textHi"][0].startswith("आज शाम आलू")
    assert alerts["warm"]["audioKey"] == "" and len(alerts["warm"]["textHi"]) == 1
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket="himrakshak-audio-123456789012")["Contents"]]
    assert sorted(keys) == ["audio/chilly/2026-12-17.mp3", "audio/cold/2026-12-17.mp3"]
    db._resource = None
