"""WhatsApp sign-up state, one item per farmer phone (waId) in the WhatsAppUsers table.

step: awaiting_location -> awaiting_crop -> registered
"""
import time
from decimal import Decimal

from common.db import to_plain, whatsapp_users_table

WINDOW_SECONDS = 24 * 3600
WINDOW_MARGIN_SECONDS = 10 * 60  # don't cut it fine


def get(wa_id):
    item = whatsapp_users_table().get_item(Key={"waId": wa_id}).get("Item")
    return to_plain(item) if item else None


def touch(wa_id, name, message_id, now=None):
    """Record an incoming message. Returns (user, is_duplicate)."""
    now = int(now if now is not None else time.time())
    table = whatsapp_users_table()
    user = get(wa_id)
    if user and user.get("lastMessageId") == message_id:
        return user, True
    kwargs = {
        "Key": {"waId": wa_id},
        "UpdateExpression": "SET lastInboundAt = :t, lastMessageId = :m, step = if_not_exists(step, :s)",
        "ExpressionAttributeValues": {":t": now, ":m": message_id, ":s": "awaiting_location"},
        "ReturnValues": "ALL_NEW",
    }
    if name:
        kwargs["UpdateExpression"] += ", #n = :n"
        kwargs["ExpressionAttributeNames"] = {"#n": "name"}
        kwargs["ExpressionAttributeValues"][":n"] = name[:60]
    result = table.update_item(**kwargs)
    return to_plain(result["Attributes"]), False


def update(wa_id, **fields):
    names, values, sets = {}, {}, []
    for i, (key, value) in enumerate(fields.items()):
        if isinstance(value, float):
            value = Decimal(str(value))
        names[f"#k{i}"] = key
        values[f":v{i}"] = value
        sets.append(f"#k{i} = :v{i}")
    whatsapp_users_table().update_item(
        Key={"waId": wa_id},
        UpdateExpression="SET " + ", ".join(sets),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def in_window(user, now=None):
    """True when we may send free-form messages (within 24 h of their last message)."""
    now = now if now is not None else time.time()
    last = (user or {}).get("lastInboundAt") or 0
    return now - float(last) < WINDOW_SECONDS - WINDOW_MARGIN_SECONDS
