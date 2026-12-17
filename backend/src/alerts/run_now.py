"""POST /run  -> start the pipeline. Body: {} (all farms) or {"farmId": "..."}."""
import json
import logging
import os
import re

import boto3

from common.http import error, ok

logger = logging.getLogger()
logger.setLevel(logging.INFO)

FARM_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

_sfn = None


def _sfn_client():
    global _sfn
    if _sfn is None:
        _sfn = boto3.client("stepfunctions")
    return _sfn


def parse_body(event):
    """Return (payload_dict, error_message). Empty body means {}."""
    raw = (event or {}).get("body")
    if not raw:
        return {}, None
    try:
        body = json.loads(raw)
    except (TypeError, ValueError):
        return None, "Request body must be valid JSON"
    if not isinstance(body, dict):
        return None, "Request body must be a JSON object"
    farm_id = body.get("farmId")
    if farm_id is None:
        return {}, None
    if not isinstance(farm_id, str) or not FARM_ID_RE.match(farm_id):
        return None, "farmId must be a valid farm id"
    return {"farmId": farm_id}, None


def handler(event, context=None):
    payload, problem = parse_body(event)
    if problem:
        return error(problem, 400)
    try:
        started = _sfn_client().start_execution(
            stateMachineArn=os.environ["STATE_MACHINE_ARN"],
            input=json.dumps(payload),
        )
    except Exception:  # noqa: BLE001
        logger.exception("start_execution failed")
        return error("Could not start the alert run", 500)
    return ok({
        "executionArn": started["executionArn"],
        "startedAt": started["startDate"].isoformat(),
    }, 202)
