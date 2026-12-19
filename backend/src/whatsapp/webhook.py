"""GET /whatsapp: Meta's webhook check.  POST /whatsapp: incoming farmer messages.

A POST from Twilio (it carries X-Twilio-Signature) must be signed with the
Twilio auth token over the exact URL Twilio called; it is answered with an
empty TwiML <Response/>. Any other POST must carry a valid X-Hub-Signature-256
(HMAC of the raw body with Meta's app secret). Anything else gets 401 and is
not processed.
"""
import base64
import hmac
import json
import logging
import os
import urllib.parse

from whatsapp import config, flow, signature, twilio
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


EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'


def _twiml(status=200):
    return {"statusCode": status, "headers": {"Content-Type": "text/xml"}, "body": EMPTY_TWIML}


def _called_urls(event, headers):
    """The URL Twilio called, as it signed it. TWILIO_WEBHOOK_URL wins if set;
    otherwise it is rebuilt from the request, with and without the stage name."""
    fixed = os.environ.get("TWILIO_WEBHOOK_URL", "").strip()
    if fixed:
        return [fixed]
    ctx = event.get("requestContext") or {}
    host = ctx.get("domainName") or headers.get("host", "")
    path = event.get("rawPath") or (ctx.get("http") or {}).get("path") or ""
    query = event.get("rawQueryString") or ""
    stage = ctx.get("stage") or ""
    paths = [path]
    if stage and stage != "$default" and not path.startswith(f"/{stage}/"):
        paths.append(f"/{stage}{path}")
    return [f"https://{host}{p}" + (f"?{query}" if query else "") for p in paths]


def receive_twilio(event, raw, headers):
    params = urllib.parse.parse_qsl(raw.decode("utf-8", "replace"), keep_blank_values=True)
    if not twilio.is_valid(_called_urls(event, headers), params, headers.get("x-twilio-signature", ""),
                           config.twilio_secret("auth-token")):
        logger.warning("rejected Twilio webhook with a bad or missing signature")
        return _twiml(401)
    if config.provider() != "twilio" or not config.enabled():
        logger.warning("Twilio is not the WhatsApp provider or is not configured; ignoring message")
        return _twiml()
    status = dict(params).get("MessageStatus") or dict(params).get("SmsStatus")
    if status and not dict(params).get("Body") and dict(params).get("NumMedia") is None:
        logger.info("whatsapp delivery via twilio id=%s status=%s error=%s", dict(params).get("MessageSid"),
                    status, dict(params).get("ErrorCode") or "")
        return _twiml()
    for msg in twilio.incoming_messages(params):
        try:
            outcome = flow.handle(msg)
            logger.info("whatsapp message type=%s outcome=%s", msg.get("type"), outcome)
        except Exception:  # noqa: BLE001 - answer 200 so Twilio doesn't report a failed webhook
            logger.exception("failed to handle a WhatsApp message")
    return _twiml()


def receive(event):
    raw = event.get("body") or ""
    raw = base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode("utf-8")
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    if "x-twilio-signature" in headers:
        return receive_twilio(event, raw, headers)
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
