"""Step (between Voice and SaveAlert): send red and amber alerts on WhatsApp,
and a short "no frost tonight" note on safe nights. The morning run sends the
safe note only when rain or fog is coming, so a calm day brings one message.

Only farms that signed up on WhatsApp have a waId on their Farms item. The
phone number is looked up here, so it never appears in Step Functions history.
This step never fails the farm: any problem is logged and the run carries on.
Output: the farm plus "whatsapp": sent | sent_text_only | template |
outside_window | opted_out | skipped | not_configured | failed.
"""
import logging

from alerts import weather
from common.db import farms_table
from whatsapp import config, deliver, users

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def notify(farm):
    level = farm.get("level")
    if level not in ("risk", "severe", "safe"):
        return "skipped"
    if level == "safe" and farm.get("slot") == "morning" and not weather.has_news(farm):
        return "skipped"
    item = farms_table().get_item(Key={"farmId": farm["farmId"]},
                                  ProjectionExpression="waId").get("Item") or {}
    wa_id = item.get("waId")
    if not wa_id:
        return "skipped"
    if not config.enabled():
        return "not_configured"
    user = users.get(wa_id) or {}
    if user.get("optedOut"):
        return "opted_out"
    if level == "safe":
        status = deliver.send_safe(wa_id, farm, user)
    else:
        status = deliver.send_alert(wa_id, farm, farm.get("audioKey"), user)
    users.update(wa_id, lastAlertDate=farm.get("date", ""), lastAlertStatus=status)
    return status


def handler(event, context=None):
    farm = event
    try:
        status = notify(farm)
    except Exception as exc:  # noqa: BLE001
        logger.warning("WhatsApp notify failed farmId=%s (%s: %s)",
                       farm.get("farmId"), type(exc).__name__, exc)
        status = "failed"
    logger.info("whatsapp farmId=%s status=%s", farm.get("farmId"), status)
    return {**farm, "whatsapp": status}
