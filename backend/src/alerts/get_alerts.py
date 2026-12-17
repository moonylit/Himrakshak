"""GET /alerts?farmId=...  -> latest 7 alerts, newest first, with 1-hour audio links."""
import logging
import os
import re

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config

from common.db import alerts_table, to_plain
from common.http import error, ok

logger = logging.getLogger()
logger.setLevel(logging.INFO)

MAX_ALERTS = 7
URL_TTL_SECONDS = 3600
FARM_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

_s3 = None


def _s3_client():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", config=Config(
            signature_version="s3v4", s3={"addressing_style": "virtual"}))
    return _s3


def presign(audio_key):
    if not audio_key:
        return None
    return _s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": os.environ["AUDIO_BUCKET"], "Key": audio_key},
        ExpiresIn=URL_TTL_SECONDS,
    )


def to_response_item(item):
    item = to_plain(item)
    return {
        "date": item["date"],
        "minTempC": item["minTempC"],
        "level": item["level"],
        "textHi": item.get("textHi", []),
        "audioUrl": presign(item.get("audioKey")),
        "source": item.get("source"),
    }


def handler(event, context=None):
    farm_id = ((event or {}).get("queryStringParameters") or {}).get("farmId", "")
    if not FARM_ID_RE.match(farm_id):
        return error("farmId query parameter is required", 400)
    try:
        result = alerts_table().query(
            KeyConditionExpression=Key("farmId").eq(farm_id),
            ScanIndexForward=False,  # newest date first
            Limit=MAX_ALERTS,
        )
        return ok([to_response_item(i) for i in result.get("Items", [])])
    except Exception:  # noqa: BLE001
        logger.exception("get_alerts failed")
        return error("Could not load alerts", 500)
