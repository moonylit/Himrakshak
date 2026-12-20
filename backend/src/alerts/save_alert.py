"""Step: persist the alert and update the farm's last* fields.

The Alerts key is (farmId, date), so a second run on the same IST day
overwrites that day's row instead of adding a duplicate.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from botocore.exceptions import ClientError

from common.db import alerts_table, farms_table

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def build_alert_item(farm, created_at=None):
    return {
        "farmId": farm["farmId"],
        "date": farm["date"],
        "minTempC": Decimal(str(farm["minTempC"])),  # DynamoDB rejects floats
        "level": farm["level"],
        "textHi": list(farm["textHi"]),
        "audioKey": farm.get("audioKey", ""),
        "source": farm["source"],
        "createdAt": created_at or datetime.now(timezone.utc).isoformat(),
        "slot": farm.get("slot", "evening"),
        "rainMm": Decimal(str(farm.get("rainMm", 0))),
        "fog": bool(farm.get("fog")),
    }


def handler(event, context=None):
    farm = event
    item = build_alert_item(farm)
    alerts_table().put_item(Item=item)

    try:
        farms_table().update_item(
            Key={"farmId": farm["farmId"]},
            UpdateExpression="SET lastLevel = :l, lastMinTempC = :t, lastAlertDate = :d",
            ConditionExpression="attribute_exists(farmId)",  # don't resurrect a deleted farm
            ExpressionAttributeValues={
                ":l": item["level"], ":t": item["minTempC"], ":d": item["date"],
            },
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        logger.warning("farm %s no longer exists; alert saved, farm not updated", farm["farmId"])

    logger.info("saved alert farmId=%s date=%s level=%s", farm["farmId"], item["date"], item["level"])
    return {"farmId": farm["farmId"], "date": item["date"], "level": item["level"], "status": "SAVED"}
