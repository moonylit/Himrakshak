"""First step of the pipeline: read the farms to process.

Input:  {}                     -> every farm
        {"farmId": "<id>"}     -> just that farm (empty list if it doesn't exist)
Output: {"farms": [ {farmId, name, village, crop, lat, lon}, ... ]}
"""
import logging

from common.db import farms_table, to_plain

logger = logging.getLogger()
logger.setLevel(logging.INFO)

FIELDS = ("farmId", "name", "village", "crop", "lat", "lon")


def _slim(item):
    return to_plain({k: item[k] for k in FIELDS if k in item})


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
    logger.info("loaded %d farm(s)%s", len(farms), f" (farmId={farm_id})" if farm_id else "")
    return {"farms": farms}
