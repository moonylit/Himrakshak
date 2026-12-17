"""JSON + CORS response helper.

STAND-IN: P2 (Ayaan) owns src/common. This minimal version exists so the P1
alert Lambdas can run and be tested before P2's version lands on main. When
P2's http.py arrives, keep P2's file as long as it exposes ok(body, status)
and error(msg, status).
"""
import json
from decimal import Decimal

CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


def _json_default(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Not JSON serialisable: {type(value).__name__}")


def ok(body, status=200):
    return {
        "statusCode": status,
        "headers": dict(CORS_HEADERS),
        "body": json.dumps(body, default=_json_default, ensure_ascii=False),
    }


def error(msg, status=400):
    return ok({"error": msg}, status)
