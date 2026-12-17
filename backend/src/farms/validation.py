"""Validation rules for POST /farms (ROADMAP section 5).

- name and village: 1 to 60 characters each
- crop: short text, 1 to 40 characters
- lat: 6 to 37 and lon: 68 to 98 (covers India), rounded to 4 decimals
"""
import math
from decimal import Decimal

from common.http import BadRequest

LAT_RANGE = (6.0, 37.0)
LON_RANGE = (68.0, 98.0)


def _text(data, field, max_len):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise BadRequest(f"{field} is required")
    value = " ".join(value.split())  # trim and collapse inner whitespace
    if len(value) > max_len:
        raise BadRequest(f"{field} must be at most {max_len} characters")
    return value


def _coord(data, field, low, high):
    value = data.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise BadRequest(f"{field} must be a number")
    try:
        number = float(value)
    except ValueError as exc:
        raise BadRequest(f"{field} must be a number") from exc
    if not math.isfinite(number) or not low <= number <= high:
        raise BadRequest(f"{field} must be between {low:g} and {high:g}")
    return Decimal(str(round(number, 4)))


def validate_farm(data):
    """Return a clean farm dict ready for DynamoDB, or raise BadRequest."""
    return {
        "name": _text(data, "name", 60),
        "village": _text(data, "village", 60),
        "crop": _text(data, "crop", 40).lower(),
        "lat": _coord(data, "lat", *LAT_RANGE),
        "lon": _coord(data, "lon", *LON_RANGE),
    }
