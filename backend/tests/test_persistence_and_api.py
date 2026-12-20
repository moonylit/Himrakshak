import json
from datetime import datetime, timezone
from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from alerts import get_alerts, load_farms, log_failure, run_now, run_status, save_alert
from common import db


@pytest.fixture
def tables():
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
        yield ddb
        db._resource = None


def add_farm(ddb, farm_id, **extra):
    ddb.Table("Farms").put_item(Item={
        "farmId": farm_id, "name": "N" + farm_id, "village": "V", "crop": "potato",
        "lat": Decimal("30.8165"), "lon": Decimal("75.1717"), "createdAt": "x", **extra})


# ---------- load_farms ----------
def test_load_all_farms_and_decimals_become_floats(tables):
    add_farm(tables, "a"); add_farm(tables, "b")
    farms = load_farms.handler({})["farms"]
    assert sorted(f["farmId"] for f in farms) == ["a", "b"]
    assert farms[0]["lat"] == 30.8165 and "createdAt" not in farms[0]
    json.dumps(farms)  # must be serialisable for Step Functions


def test_load_single_farm_missing_farm_and_empty_table(tables):
    add_farm(tables, "a"); add_farm(tables, "b")
    assert [f["farmId"] for f in load_farms.handler({"farmId": "b"})["farms"]] == ["b"]
    assert load_farms.handler({"farmId": "nope"}) == {"farms": []}
    for farm_id in ("a", "b"):
        tables.Table("Farms").delete_item(Key={"farmId": farm_id})
    assert load_farms.handler({}) == {"farms": []}


# ---------- save_alert ----------
ALERT = {"farmId": "a", "date": "2026-12-17", "minTempC": -1.5, "level": "severe",
         "textHi": ["एक", "दो", "तीन"], "audioKey": "audio/a/2026-12-17.mp3", "source": "bedrock"}


def test_alert_item_serialisation_uses_decimal():
    item = save_alert.build_alert_item(ALERT, created_at="t")
    assert item["minTempC"] == Decimal("-1.5") and isinstance(item["minTempC"], Decimal)
    assert set(item) == {"farmId", "date", "minTempC", "level", "textHi", "audioKey", "source", "createdAt",
                         "slot", "rainMm", "fog"}
    assert item["slot"] == "evening" and item["rainMm"] == Decimal("0") and item["fog"] is False
    datetime.fromisoformat(save_alert.build_alert_item(ALERT)["createdAt"])


def test_save_writes_alert_and_updates_farm(tables):
    add_farm(tables, "a")
    assert save_alert.handler(ALERT)["status"] == "SAVED"
    row = tables.Table("Alerts").get_item(Key={"farmId": "a", "date": "2026-12-17"})["Item"]
    assert row["level"] == "severe" and row["textHi"] == ["एक", "दो", "तीन"]
    farm = tables.Table("Farms").get_item(Key={"farmId": "a"})["Item"]
    assert (farm["lastLevel"], farm["lastMinTempC"], farm["lastAlertDate"]) == \
           ("severe", Decimal("-1.5"), "2026-12-17")
    assert farm["name"] == "Na"  # other attributes untouched


def test_same_day_run_overwrites_not_duplicates(tables):
    add_farm(tables, "a")
    save_alert.handler(ALERT)
    save_alert.handler({**ALERT, "minTempC": 1.0, "level": "risk", "source": "fallback"})
    items = tables.Table("Alerts").scan()["Items"]
    assert len(items) == 1 and items[0]["level"] == "risk" and items[0]["minTempC"] == Decimal("1.0")


def test_save_for_deleted_farm_does_not_recreate_it(tables):
    assert save_alert.handler(ALERT)["status"] == "SAVED"
    assert "Item" not in tables.Table("Farms").get_item(Key={"farmId": "a"})
    assert len(tables.Table("Alerts").scan()["Items"]) == 1


def test_log_failure_marks_farm_failed():
    out = log_failure.handler({"farmId": "a", "error": {"Error": "States.TaskFailed", "Cause": "boom"}})
    assert out == {"farmId": "a", "status": "FAILED", "error": "States.TaskFailed"}


# ---------- GET /alerts ----------
def seed_alerts(ddb, n, farm_id="a"):
    for day in range(1, n + 1):
        ddb.Table("Alerts").put_item(Item={
            "farmId": farm_id, "date": f"2026-12-{day:02d}", "minTempC": Decimal("-1") if day == n else Decimal("1.5"),
            "level": "severe", "textHi": ["x", "y", "z"],
            "audioKey": f"audio/{farm_id}/2026-12-{day:02d}.mp3" if day % 2 else "",
            "source": "bedrock", "createdAt": "t"})


def event(**params):
    return {"queryStringParameters": params or None}


def test_get_alerts_returns_latest_seven_newest_first_with_presigned_urls(tables):
    seed_alerts(tables, 10)
    resp = get_alerts.handler(event(farmId="a"))
    body = json.loads(resp["body"])
    assert resp["statusCode"] == 200 and resp["headers"]["Access-Control-Allow-Origin"]
    assert [a["date"] for a in body] == [f"2026-12-{d:02d}" for d in range(10, 3, -1)]
    assert set(body[0]) == {"date", "minTempC", "level", "textHi", "audioUrl", "source"}
    assert body[0]["minTempC"] == -1 and body[0]["audioUrl"] is None      # day 10: no audio
    with_audio = next(a for a in body if a["date"] == "2026-12-09")
    url = with_audio["audioUrl"]
    assert "himrakshak-audio-123456789012" in url and "audio/a/2026-12-09.mp3" in url
    assert "X-Amz-Expires=3600" in url and "X-Amz-Signature" in url


def test_get_alerts_unknown_farm_is_empty_list_and_params_validated(tables):
    assert json.loads(get_alerts.handler(event(farmId="zzz"))["body"]) == []
    for bad in (event(), event(farmId=""), event(farmId="a b"), event(farmId="x" * 65), {"queryStringParameters": None}):
        resp = get_alerts.handler(bad)
        assert resp["statusCode"] == 400 and "error" in json.loads(resp["body"])


# ---------- POST /run ----------
class FakeSfn:
    def __init__(self, status="RUNNING"):
        self.started, self.status = [], status

    def start_execution(self, **kw):
        self.started.append(kw)
        return {"executionArn": "arn:aws:states:ap-south-1:123456789012:execution:himrakshak:abc",
                "startDate": datetime(2026, 12, 17, 12, 30, tzinfo=timezone.utc)}

    def describe_execution(self, executionArn):
        return {"status": self.status}


@pytest.mark.parametrize("body, expected_input", [
    (None, {}), ("", {}), ("{}", {}), (json.dumps({"farmId": "farm-123"}), {"farmId": "farm-123"}),
])
def test_run_now_starts_execution_returns_202(monkeypatch, body, expected_input):
    fake = FakeSfn()
    monkeypatch.setattr(run_now, "_sfn", fake)
    resp = run_now.handler({"body": body})
    out = json.loads(resp["body"])
    assert resp["statusCode"] == 202 and out["executionArn"].startswith("arn:aws:states")
    assert out["startedAt"].startswith("2026-12-17T12:30")
    assert json.loads(fake.started[0]["input"]) == expected_input
    assert fake.started[0]["stateMachineArn"].endswith(":stateMachine:himrakshak")


@pytest.mark.parametrize("body", ["not json", "[1]", '"x"', json.dumps({"farmId": 5}),
                                  json.dumps({"farmId": "bad id!"}), json.dumps({"farmId": ""})])
def test_run_now_rejects_bad_bodies(monkeypatch, body):
    fake = FakeSfn()
    monkeypatch.setattr(run_now, "_sfn", fake)
    assert run_now.handler({"body": body})["statusCode"] == 400
    assert fake.started == []


# ---------- GET /run/status ----------
OUR_ARN = "arn:aws:states:ap-south-1:123456789012:execution:himrakshak:abc"


@pytest.mark.parametrize("sfn_status, expected", [
    ("RUNNING", "RUNNING"), ("SUCCEEDED", "SUCCEEDED"), ("FAILED", "FAILED"),
    ("TIMED_OUT", "FAILED"), ("ABORTED", "FAILED"),
])
def test_run_status_maps_statuses(monkeypatch, sfn_status, expected):
    monkeypatch.setattr(run_status, "_sfn", FakeSfn(sfn_status))
    resp = run_status.handler(event(executionArn=OUR_ARN))
    assert resp["statusCode"] == 200 and json.loads(resp["body"]) == {"status": expected}


@pytest.mark.parametrize("params", [
    {}, {"executionArn": ""}, {"executionArn": "garbage"},
    {"executionArn": "arn:aws:states:ap-south-1:123456789012:stateMachine:himrakshak"},
    {"executionArn": "arn:aws:states:ap-south-1:123456789012:execution:other-machine:abc"},
])
def test_run_status_validates_arn(monkeypatch, params):
    monkeypatch.setattr(run_status, "_sfn", FakeSfn())
    assert run_status.handler({"queryStringParameters": params or None})["statusCode"] == 400
