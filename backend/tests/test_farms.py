"""Unit tests for the farm API (P2). Uses an in-memory fake table, no AWS needed."""
import base64
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("FARMS_TABLE", "Farms")

from farms import create_farm, list_farms  # noqa: E402

GOOD = {"name": "Gurpreet", "village": "Moga", "crop": "potato", "lat": 30.8165, "lon": 75.1717}


class FakeTable:
    def __init__(self, items=None, page_size=None):
        self.items = {i["farmId"]: i for i in (items or [])}
        self.page_size = page_size

    def put_item(self, Item, ConditionExpression=None):  # noqa: N803
        assert all(not isinstance(v, float) for v in Item.values()), "DynamoDB rejects floats"
        self.items[Item["farmId"]] = dict(Item)

    def scan(self, ExclusiveStartKey=None):  # noqa: N803
        items = sorted(self.items.values(), key=lambda i: i["farmId"])
        start = 0
        if ExclusiveStartKey:
            start = [i["farmId"] for i in items].index(ExclusiveStartKey["farmId"]) + 1
        size = self.page_size or len(items)
        page = items[start:start + size]
        out = {"Items": page}
        if start + size < len(items):
            out["LastEvaluatedKey"] = {"farmId": page[-1]["farmId"]}
        return out


@pytest.fixture
def table(monkeypatch):
    t = FakeTable()
    monkeypatch.setattr(create_farm, "farms_table", lambda: t)
    monkeypatch.setattr(list_farms, "farms_table", lambda: t)
    return t


def post(body, raw=False, b64=False):
    payload = body if raw else json.dumps(body)
    if b64:
        payload = base64.b64encode(payload.encode()).decode()
    return create_farm.handler({"body": payload, "isBase64Encoded": b64})


def test_create_farm_returns_201_and_saves(table):
    res = post(GOOD)
    assert res["statusCode"] == 201
    farm_id = json.loads(res["body"])["farmId"]
    saved = table.items[farm_id]
    assert saved["lat"] == Decimal("30.8165") and saved["lon"] == Decimal("75.1717")
    assert saved["crop"] == "potato" and saved["createdAt"]
    assert "lastLevel" not in saved
    assert res["headers"]["Access-Control-Allow-Origin"]


def test_create_farm_accepts_base64_body_and_numeric_strings(table):
    res = post({**GOOD, "lat": "30.81654", "lon": "75.17174"}, b64=True)
    assert res["statusCode"] == 201
    saved = next(iter(table.items.values()))
    assert saved["lat"] == Decimal("30.8165")


def test_hindi_names_are_kept(table):
    res = post({**GOOD, "name": "  गुरप्रीत   सिंह ", "village": "मोगा"})
    assert res["statusCode"] == 201
    saved = next(iter(table.items.values()))
    assert saved["name"] == "गुरप्रीत सिंह"


@pytest.mark.parametrize("change, message", [
    ({"lat": 40}, "lat must be between 6 and 37"),
    ({"lat": 5.9}, "lat must be between 6 and 37"),
    ({"lon": 99}, "lon must be between 68 and 98"),
    ({"lat": "north"}, "lat must be a number"),
    ({"lat": True}, "lat must be a number"),
    ({"lat": None}, "lat must be a number"),
    ({"name": ""}, "name is required"),
    ({"name": "   "}, "name is required"),
    ({"village": "x" * 61}, "village must be at most 60 characters"),
    ({"crop": 5}, "crop is required"),
])
def test_bad_input_returns_400(table, change, message):
    res = post({**GOOD, **change})
    assert res["statusCode"] == 400
    assert json.loads(res["body"]) == {"error": message}
    assert table.items == {}


@pytest.mark.parametrize("body", ["", "not json", "[1, 2]"])
def test_bad_body_returns_400(table, body):
    res = post(body, raw=True)
    assert res["statusCode"] == 400
    assert "error" in json.loads(res["body"])


def test_nan_latitude_is_rejected(table):
    res = post('{"name":"a","village":"b","crop":"c","lat":NaN,"lon":75}', raw=True)
    assert res["statusCode"] == 400


def test_edges_are_allowed(table):
    assert post({**GOOD, "lat": 6, "lon": 68})["statusCode"] == 201
    assert post({**GOOD, "lat": 37, "lon": 98})["statusCode"] == 201


def test_list_farms_sorted_by_name_with_contract_fields(table):
    for name in ["mohan", "Anita", "baldev"]:
        post({**GOOD, "name": name})
    first = next(iter(table.items.values()))
    first.update(lastLevel="risk", lastMinTempC=Decimal("1.5"), lastAlertDate="2026-12-18")

    res = list_farms.handler({})
    assert res["statusCode"] == 200
    farms = json.loads(res["body"])
    assert [f["name"] for f in farms] == ["Anita", "baldev", "mohan"]
    assert set(farms[0]) == {"farmId", "name", "village", "crop", "lat", "lon",
                             "lastLevel", "lastMinTempC", "lastAlertDate"}
    updated = next(f for f in farms if f["farmId"] == first["farmId"])
    assert updated["lastLevel"] == "risk" and updated["lastMinTempC"] == 1.5
    untouched = next(f for f in farms if f["farmId"] != first["farmId"])
    assert untouched["lastLevel"] is None and untouched["lat"] == 30.8165


def test_list_farms_reads_every_page(table):
    table.page_size = 2
    for i in range(5):
        post({**GOOD, "name": f"farm {i}"})
    farms = json.loads(list_farms.handler({})["body"])
    assert len(farms) == 5


def test_list_farms_empty(table):
    res = list_farms.handler({})
    assert json.loads(res["body"]) == []


def test_database_error_returns_500(monkeypatch):
    def broken():
        raise RuntimeError("boom")
    monkeypatch.setattr(list_farms, "farms_table", broken)
    monkeypatch.setattr(create_farm, "farms_table", broken)
    assert list_farms.handler({})["statusCode"] == 500
    assert post(GOOD)["statusCode"] == 500
