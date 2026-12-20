"""First step of the pipeline: read the farms to process.

Input:  {}                     -> every farm
        {"farmId": "<id>"}     -> just that farm (empty list if it doesn't exist)
        "slot": "morning" | "evening" may be added to either; it is passed on
        to every farm (the 6 AM and 6 PM schedules set it).
Output: {"farms": [ {farmId, name, village, crop, lat, lon[, slot]}, ... ]}
"""
import logging

from common.db import farms_table, to_plain
from common.place import short_place

logger = logging.getLogger()
logger.setLevel(logging.INFO)

FIELDS = ("farmId", "name", "village", "crop", "lat", "lon")


def _slim(item):
    farm = to_plain({k: item[k] for k in FIELDS if k in item})
    if "village" in farm:
        farm["village"] = short_place(farm["village"])
    return farm


def _is_valid(farm):
    return all(k in farm for k in ("farmId", "lat", "lon"))


def handler(event, context=None):
    farm_id = (event or {}).get("farmId")
    table = farms_table()

    if farm_id:
        item = table.get_item(Key={"farmId": farm_id}).get("Item")
        items = [item] if item else []
    else:
        items, kwargs = [], {}
        while True:
            page = table.scan(**kwargs)
            items.extend(page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    farms = [f for f in (_slim(i) for i in items) if _is_valid(f)]
    slot = (event or {}).get("slot")
    if slot in ("morning", "evening"):
        farms = [{**f, "slot": slot} for f in farms]
    logger.info("loaded %d farm(s)%s", len(farms), f" (farmId={farm_id})" if farm_id else "")
    return {"farms": farms}
