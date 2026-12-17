"""POST /farms  { name, village, crop, lat, lon }  ->  201 { farmId }"""
import logging
import uuid
from datetime import datetime, timezone

from common.db import farms_table
from common.http import BadRequest, error, json_body, ok
from farms.validation import validate_farm

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context=None):
    try:
        farm = validate_farm(json_body(event))
    except BadRequest as exc:
        return error(str(exc), 400)

    farm["farmId"] = str(uuid.uuid4())
    farm["createdAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        # The last* fields are left out until the alert engine's first run.
        farms_table().put_item(Item=farm, ConditionExpression="attribute_not_exists(farmId)")
    except Exception:  # noqa: BLE001
        logger.exception("create_farm failed")
        return error("Could not save the farm", 500)

    logger.info("created farm %s (%s, %s)", farm["farmId"], farm["village"], farm["crop"])
    return ok({"farmId": farm["farmId"]}, 201)
