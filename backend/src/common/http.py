"""JSON + CORS response helpers shared by every API Lambda.

The HTTP API's CORS settings in template.yaml decide which origins the browser
accepts; these headers keep direct Lambda responses (and local tests) consistent.
"""
import base64
import json
from decimal import Decimal

CORS_HEADERS = {
    "Content-Type": "application/json; charset=utf-8",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


def _json_default(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Not JSON serialisable: {type(value).__name__}")


def ok(body, status=200):
    """Return an API Gateway proxy response with a JSON body."""
    return {
        "statusCode": status,
        "headers": dict(CORS_HEADERS),
        "body": json.dumps(body, default=_json_default, ensure_ascii=False),
    }


def error(msg, status=400):
    """Return the contract's error shape: { "error": "message" }."""
    return ok({"error": msg}, status)


class BadRequest(ValueError):
    """Raised for client mistakes; the handler turns it into a 400."""


def json_body(event):
    """Parse the request body as a JSON object, or raise BadRequest."""
    raw = (event or {}).get("body") or ""
    if (event or {}).get("isBase64Encoded"):
        try:
            raw = base64.b64decode(raw).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise BadRequest("Body is not valid UTF-8") from exc
    if not raw.strip():
        raise BadRequest("Request body is required")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise BadRequest("Body must be valid JSON") from exc
    if not isinstance(data, dict):
        raise BadRequest("Body must be a JSON object")
    return data
