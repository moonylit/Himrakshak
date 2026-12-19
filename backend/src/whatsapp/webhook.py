"""GET /whatsapp: Meta's webhook check.  POST /whatsapp: incoming farmer messages.

Every POST must carry a valid X-Hub-Signature-256 (HMAC of the raw body with the
app secret); anything else gets 401 and is not processed.
"""
import base64
import hmac
import json
import logging

from whatsapp import config, flow, signature
from whatsapp.parse import incoming_messages, status_updates

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _text(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "text/plain"}, "body": body}


def verify(params):
    expected = config.secret("verify-token")
    token = params.get("hub.verify_token") or ""
    if (params.get("hub.mode") == "subscribe" and expected
            and hmac.compare_digest(token.encode(), expected.encode())):
        return _text(200, params.get("hub.challenge") or "")
    return _text(403, "Forbidden")


def receive(event):
    raw = event.get("body") or ""
    raw = base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode("utf-8")
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    if not signature.is_valid(raw, headers.get("x-hub-signature-256", ""), config.secret("app-secret")):
        logger.warning("rejected webhook with a bad or missing signature")
        return _text(401, "Bad signature")
    try:
        payload = json.loads(raw)
    except ValueError:
        return _text(400, "Bad JSON")
    if not config.enabled():
        logger.warning("WhatsApp is not configured; ignoring message")
        return _text(200, "ok")
    for st in status_updates(payload):
        if st["errors"]:
            for err in st["errors"]:
                logger.warning("whatsapp delivery id=%s status=%s error=%s %s: %s",
                               st["id"], st["status"], err["code"], err["title"], err["details"])
        else:
            logger.info("whatsapp delivery id=%s status=%s", st["id"], st["status"])
    for msg in incoming_messages(payload):
        try:
            outcome = flow.handle(msg)
            logger.info("whatsapp message type=%s outcome=%s", msg.get("type"), outcome)
        except Exception:  # noqa: BLE001 - answer 200 so Meta doesn't resend forever
            logger.exception("failed to handle a WhatsApp message")
    return _text(200, "ok")


def handler(event, context=None):
    method = ((event or {}).get("requestContext") or {}).get("http", {}).get("method", "")
    if method == "GET":
        return verify((event or {}).get("queryStringParameters") or {})
    if method == "POST":
        return receive(event or {})
    return _text(405, "Method not allowed")
