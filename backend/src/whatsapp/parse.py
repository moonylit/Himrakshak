"""Turn a WhatsApp webhook payload into a flat list of incoming messages.

Status updates (sent, delivered, read, failed) carry no "messages"; they are
read separately by status_updates(), which keeps no phone number.
A tap on a reply button or list row comes back as type "interactive" with
"choice" (the id we gave it) and "text" (its title).
"""


def incoming_messages(payload):
    out = []
    for entry in (payload or {}).get("entry") or []:
        for change in entry.get("changes") or []:
            if change.get("field") != "messages":
                continue
            value = change.get("value") or {}
            names = {c.get("wa_id"): ((c.get("profile") or {}).get("name") or "")
                     for c in value.get("contacts") or []}
            for msg in value.get("messages") or []:
                sender = str(msg.get("from") or "")
                if not sender.isdigit():
                    continue
                item = {
                    "id": msg.get("id") or "",
                    "from": sender,
                    "name": names.get(sender, ""),
                    "timestamp": msg.get("timestamp") or "",
                    "type": msg.get("type") or "",
                }
                if item["type"] == "text":
                    item["text"] = (msg.get("text") or {}).get("body") or ""
                elif item["type"] == "location":
                    loc = msg.get("location") or {}
                    item["location"] = {
                        "lat": loc.get("latitude"), "lon": loc.get("longitude"),
                        "name": loc.get("name") or "", "address": loc.get("address") or "",
                    }
                elif item["type"] == "audio":
                    audio = msg.get("audio") or {}
                    item["audio"] = {"id": audio.get("id") or "", "mime_type": audio.get("mime_type") or "",
                                     "voice": bool(audio.get("voice"))}
                elif item["type"] == "button":
                    item["text"] = (msg.get("button") or {}).get("text") or ""
                elif item["type"] == "interactive":
                    # A tap on one of our reply buttons or list rows.
                    inter = msg.get("interactive") or {}
                    choice = inter.get("button_reply") or inter.get("list_reply") or {}
                    item["choice"] = str(choice.get("id") or "")
                    item["text"] = str(choice.get("title") or "")
                out.append(item)
    return out


def status_updates(payload):
    """Meta's delivery reports for messages we sent: id, status and any errors.

    The recipient's number is left out on purpose, so these can go in the logs.
    """
    out = []
    for entry in (payload or {}).get("entry") or []:
        for change in entry.get("changes") or []:
            if change.get("field") != "messages":
                continue
            for st in (change.get("value") or {}).get("statuses") or []:
                errors = []
                for err in st.get("errors") or []:
                    details = ((err.get("error_data") or {}).get("details") or err.get("message") or "")
                    errors.append({"code": err.get("code"), "title": str(err.get("title") or "")[:200],
                                   "details": str(details)[:300]})
                out.append({"id": str(st.get("id") or ""), "status": str(st.get("status") or ""),
                            "errors": errors})
    return out
