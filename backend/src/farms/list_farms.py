"""GET /farms  ->  200 [ { farmId, name, village, crop, lat, lon, lastLevel, lastMinTempC, lastAlertDate } ]

Sorted by name. The last* fields are null until the alert engine has run for that farm.
"""
import logging

from common.db import farms_table, to_plain
from common.place import short_place
from common.http import error, ok

logger = logging.getLogger()
logger.setLevel(logging.INFO)

FIELDS = ("farmId", "name", "village", "crop", "lat", "lon")
LAST_FIELDS = ("lastLevel", "lastMinTempC", "lastAlertDate")


def to_response_item(item):
    item = to_plain(item)
    farm = {k: item.get(k) for k in FIELDS}
    if farm["village"]:
        farm["village"] = short_place(farm["village"])
    for k in LAST_FIELDS:
        farm[k] = item.get(k) if item.get(k) not in ("", None) else None
    return farm


def scan_all(table):
    items, kwargs = [], {}
    while True:
        page = table.scan(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def handler(event, context=None):
    try:
        farms = [to_response_item(i) for i in scan_all(farms_table())]
    except Exception:  # noqa: BLE001
        logger.exception("list_farms failed")
        return error("Could not load farms", 500)
    farms.sort(key=lambda f: ((f["name"] or "").casefold(), f["farmId"] or ""))
    return ok(farms)
