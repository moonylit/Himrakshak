"""Tiny client for Meta's WhatsApp Cloud API (Graph API), using only the stdlib.

Every call needs the phone number id (env) and the access token (SSM).
Errors raise GraphError; callers decide whether that matters.

When WHATSAPP_PROVIDER is twilio (the default), each public function below
hands over to twilio.py, so the rest of the code calls one module either way.
"""
import json
import logging
import urllib.error
import urllib.request
import uuid

from whatsapp import config

logger = logging.getLogger()

GRAPH_HOST = "https://graph.facebook.com"
TIMEOUT_SECONDS = 10


class GraphError(RuntimeError):
    pass


def _url(path):
    return f"{GRAPH_HOST}/{config.graph_version()}/{path.lstrip('/')}"


def _open(request):
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.read(), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode("utf-8", "replace")
        raise GraphError(f"Graph API {exc.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GraphError(f"Graph API unreachable: {exc}") from None


def _auth():
    token = config.secret("access-token")
    if not token:
        raise GraphError("WhatsApp access token is not set")
    return {"Authorization": f"Bearer {token}"}


def _post_json(path, payload):
    request = urllib.request.Request(
        _url(path),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={**_auth(), "Content-Type": "application/json"},
        method="POST",
    )
    body, _ = _open(request)
    return json.loads(body or b"{}")


def _send(to, message):
    payload = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, **message}
    result = _post_json(f"{config.phone_number_id()}/messages", payload)
    ids = [m.get("id") for m in result.get("messages", [])]
    logger.info("whatsapp sent type=%s id=%s", message.get("type"), ids[0] if ids else None)
    return ids[0] if ids else None


def _twilio():
    """twilio.py when Twilio is the provider, else None."""
    if config.provider() == "twilio":
        from whatsapp import twilio  # noqa: PLC0415 - twilio imports GraphError from here

        return twilio
    return None


# --- sending -----------------------------------------------------------------

def send_text(to, text):
    if _twilio():
        return _twilio().send_text(to, text)
    return _send(to, {"type": "text", "text": {"body": text[:4096], "preview_url": False}})


def send_audio(to, media_id, voice=False):
    if _twilio():
        return _twilio().send_audio(to, media_id, voice)
    audio = {"id": media_id}
    if voice:
        audio["voice"] = True  # shows as a voice note; needs OGG/Opus
    return _send(to, {"type": "audio", "audio": audio})


def send_template(to, name, language, body_params):
    if _twilio():
        return _twilio().send_template(to, name, language, body_params)
    template = {"name": name, "language": {"code": language}}
    if body_params:
        template["components"] = [{
            "type": "body",
            "parameters": [{"type": "text", "text": str(p)} for p in body_params],
        }]
    return _send(to, {"type": "template", "template": template})


def send_location_request(to, body):
    """A message with WhatsApp's own "Send location" button: one tap, nothing to type."""
    if _twilio():
        return _twilio().send_location_request(to, body)
    return _send(to, {"type": "interactive", "interactive": {
        "type": "location_request_message",
        "body": {"text": body[:1024]},
        "action": {"name": "send_location"},
    }})


def send_buttons(to, body, buttons, image_id=None):
    """Up to 3 reply buttons, optionally under a picture. buttons: [(id, title), ...]."""
    if _twilio():
        return _twilio().send_buttons(to, body, buttons, image_id)
    interactive = {
        "type": "button",
        "body": {"text": body[:1024]},
        "action": {"buttons": [
            {"type": "reply", "reply": {"id": bid[:256], "title": title[:20]}}
            for bid, title in buttons[:3]
        ]},
    }
    if image_id:
        interactive["header"] = {"type": "image", "image": {"id": image_id}}
    return _send(to, {"type": "interactive", "interactive": interactive})


def send_list(to, body, button, sections):
    """A list the farmer opens with one button.

    sections: [(title, rows)], rows: [(id, title)] or [(id, title, description)].
    WhatsApp allows 10 rows in all, titles of 24 characters and descriptions of 72.
    """
    if _twilio():
        return _twilio().send_list(to, body, button, sections)
    left = 10
    out = []
    for title, rows in sections:
        rows = rows[:left]
        if not rows:
            break
        left -= len(rows)
        items = []
        for row in rows:
            item = {"id": row[0][:200], "title": row[1][:24]}
            if len(row) > 2 and row[2]:
                item["description"] = row[2][:72]
            items.append(item)
        section = {"rows": items}
        if title:
            section["title"] = title[:24]
        out.append(section)
    return _send(to, {"type": "interactive", "interactive": {
        "type": "list",
        "body": {"text": body[:4096]},
        "action": {"button": button[:20], "sections": out},
    }})


def mark_read(message_id):
    if _twilio():
        return _twilio().mark_read(message_id)
    _post_json(f"{config.phone_number_id()}/messages",
               {"messaging_product": "whatsapp", "status": "read", "message_id": message_id})


# --- media -------------------------------------------------------------------

def upload_media(data, mime_type, filename):
    """Upload bytes to WhatsApp and return the media id."""
    if _twilio():
        return _twilio().upload_media(data, mime_type, filename)
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="messaging_product"\r\n\r\nwhatsapp\r\n'.encode(),
        f'--{boundary}\r\nContent-Disposition: form-data; name="type"\r\n\r\n{mime_type}\r\n'.encode(),
        (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
         f"Content-Type: {mime_type}\r\n\r\n").encode(),
        data,
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    request = urllib.request.Request(
        _url(f"{config.phone_number_id()}/media"),
        data=b"".join(parts),
        headers={**_auth(), "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    body, _ = _open(request)
    media_id = json.loads(body or b"{}").get("id")
    if not media_id:
        raise GraphError("Media upload returned no id")
    return media_id


def download_media(media_id, max_bytes=16 * 1024 * 1024):
    """Fetch an incoming media file. Returns (bytes, mime_type)."""
    if _twilio():
        return _twilio().download_media(media_id, max_bytes)
    request = urllib.request.Request(_url(media_id), headers=_auth())
    body, _ = _open(request)
    info = json.loads(body or b"{}")
    url = info.get("url")
    if not url or not url.startswith("https://"):
        raise GraphError("Media lookup returned no https URL")
    # The URL is only valid for 5 minutes and also needs the bearer token.
    data, content_type = _open(urllib.request.Request(url, headers=_auth()))
    if len(data) > max_bytes:
        raise GraphError("Media file is too large")
    return data, info.get("mime_type") or content_type
