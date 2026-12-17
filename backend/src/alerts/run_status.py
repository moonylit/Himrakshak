"""GET /run/status?executionArn=...  -> {"status": RUNNING | SUCCEEDED | FAILED}."""
import logging
import os
import re

import boto3

from common.http import error, ok

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ARN_RE = re.compile(r"^arn:aws:states:[a-z0-9-]+:\d{12}:execution:[A-Za-z0-9_-]{1,80}:[A-Za-z0-9_.:-]{1,128}$")

_sfn = None


def _sfn_client():
    global _sfn
    if _sfn is None:
        _sfn = boto3.client("stepfunctions")
    return _sfn


def normalise(status):
    """Step Functions has more terminal states; the API contract has three."""
    if status in ("RUNNING", "SUCCEEDED"):
        return status
    return "FAILED"  # FAILED, TIMED_OUT, ABORTED, PENDING_REDRIVE...


def belongs_to_our_machine(execution_arn):
    machine_arn = os.environ.get("STATE_MACHINE_ARN", "")
    return execution_arn.startswith(machine_arn.replace(":stateMachine:", ":execution:") + ":")


def handler(event, context=None):
    arn = ((event or {}).get("queryStringParameters") or {}).get("executionArn", "")
    if not ARN_RE.match(arn) or not belongs_to_our_machine(arn):
        return error("executionArn query parameter is missing or invalid", 400)
    try:
        described = _sfn_client().describe_execution(executionArn=arn)
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ in ("ExecutionDoesNotExist", "InvalidArn"):
            return error("Execution not found", 400)
        logger.exception("describe_execution failed")
        return error("Could not read run status", 500)
    return ok({"status": normalise(described["status"])})
