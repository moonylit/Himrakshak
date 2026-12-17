"""DynamoDB helpers: table names come from environment variables.

STAND-IN: P2 (Ayaan) owns src/common. Keep P2's version when it lands, as long
as FARMS_TABLE / ALERTS_TABLE are still read from the environment.
"""
import os
from decimal import Decimal

import boto3

_resource = None


def _ddb():
    global _resource
    if _resource is None:
        _resource = boto3.resource("dynamodb")
    return _resource


def farms_table():
    return _ddb().Table(os.environ["FARMS_TABLE"])


def alerts_table():
    return _ddb().Table(os.environ["ALERTS_TABLE"])


def to_plain(value):
    """Convert DynamoDB Decimals (recursively) to int/float for JSON."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_plain(v) for v in value]
    return value
