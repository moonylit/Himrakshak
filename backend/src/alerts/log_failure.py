"""Supporting step: record a per-farm failure so the run can carry on.

Receives {"farmId", "error": {"Error", "Cause"}} from a Catch in the Map and
returns a FAILED marker for that farm.
"""
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context=None):
    error = event.get("error") or {}
    logger.error("farm failed farmId=%s error=%s cause=%s",
                 event.get("farmId"), error.get("Error"), str(error.get("Cause"))[:500])
    return {
        "farmId": event.get("farmId"),
        "status": "FAILED",
        "error": error.get("Error", "Unknown"),
    }
