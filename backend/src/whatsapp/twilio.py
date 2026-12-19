"""WhatsApp through Twilio's WhatsApp Sandbox, using only the stdlib.

Meta keeps our own WhatsApp Business account from sending until the business
is verified, so by default messages go through Twilio instead:

  Incoming  Twilio POSTs each message form-encoded to our webhook, signed with
            X-Twilio-Signature (HMAC-SHA1 of the full URL plus every parameter's
            name and value, sorted by name, keyed with the auth token, base64).
            We answer 200 with an empty TwiML <Response/> and reply through the
            REST API, as with Meta.
  Outgoing  POST /2010-04-01/Accounts/{sid}/Messages.json with Basic auth.
            One media item per message, fetched by Twilio from a public https
            URL: we put the file in our S3 bucket under whatsapp-out/ and send
            a presigned link (deleted by the bucket's 30-day rule).

The sandbox has no buttons, lists or location-request messages, so those go
as numbered text (menus.py) and plain instructions. The functions here mirror
graph.py's, and graph.py hands over to them when WHATSAPP_PROVIDER is twilio.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid

from whatsapp import config

logger = logging.getLogger()

API_HOST = "https://api.twilio.com"
TIMEOUT_SECONDS = 10
MAX_BODY = 1600          # Twilio's limit for one WhatsApp message body
MEDIA_URL_SECONDS = 3600
OUT_PREFIX = "whatsapp-out/"

_s3 = None


def _s3_client():
    global _s3
    if _s3 is None:
        import boto3  # noqa: PLC0415

        _s3 = boto3.client("s3")
    return _s3


def _error(message):
    from whatsapp.graph import GraphError  # noqa: PLC0415 - graph imports this module

    return GraphError(message)


# --- signatures and incoming messages -------------------------------------------

def expected_signature(url, params, auth_token):
    data = url + "".join(f"{k}{v}" for k, v in sorted(params, key=lambda kv: (kv[0], kv[1])))
    digest = hmac.new(auth_token.encode("utf-8"), data.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def is_valid(urls, params, header, auth_token):
    """True when the header matches the signature for any of the candidate URLs."""
    if not auth_token or not header:
        return False
    return any(hmac.compare_digest(expected_signature(u, params, auth_token), header.strip()) for u in urls)


def _number(value):
    value = str(value or "").replace("whatsapp:", "").strip().lstrip("+")
    return value if value.isdigit() else ""


def incoming_messages(params):
    """Twilio's form fields (list of pairs) -> the same flat messages parse.py gives for Meta."""
    form = dict(params)
    sender = _number(form.get("WaId")) or _number(form.get("From"))
    if not sender or not form.get("MessageSid"):
        return []
    item = {"id": form["MessageSid"], "from": sender, "name": (form.get("ProfileName") or "")[:60],
            "timestamp": "", "type": "text", "text": form.get("Body") or ""}
    try:
        media_count = int(form.get("NumMedia") or 0)
    except ValueError:
        media_count = 0
    if form.get("Latitude") and form.get("Longitude"):
        item["type"] = "location"
        item["location"] = {"lat": form["Latitude"], "lon": form["Longitude"],
                            "name": form.get("Label") or "", "address": form.get("Address") or ""}
    elif media_count > 0:
        mime = form.get("MediaContentType0") or ""
        if mime.startswith("audio/"):
            item["type"] = "audio"
            item["audio"] = {"id": form.get("MediaUrl0") or "", "mime_type": mime, "voice": True}
        else:
            item["type"] = "media"
    return [item]


# --- sending ---------------------------------------------------------------------

def _auth_header():
    sid, token = config.twilio_secret("account-sid"), config.twilio_secret("auth-token")
    if not sid or not token:
        raise _error("Twilio account SID or auth token is not set")
    return sid, "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode()


def _post_form(fields):
    sid, auth = _auth_header()
    request = urllib.request.Request(
        f"{API_HOST}/2010-04-01/Accounts/{urllib.parse.quote(sid)}/Messages.json",
        data=urllib.parse.urlencode(fields).encode("utf-8"),
        headers={"Authorization": auth, "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - fixed https host
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode("utf-8", "replace")
        raise _error(f"Twilio {exc.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise _error(f"Twilio unreachable: {exc}") from None


def _send(to, body="", media_url=None, kind="text"):
    fields = {"From": config.twilio_from(), "To": f"whatsapp:+{_number(to)}"}
    if body:
        fields["Body"] = body[:MAX_BODY]
    if media_url:
        fields["MediaUrl"] = media_url
    result = _post_form(fields)
    sid = result.get("sid")
    logger.info("whatsapp sent via twilio type=%s id=%s status=%s", kind, sid, result.get("status"))
    return sid


def _media_url(key):
    return _s3_client().generate_presigned_url(
        "get_object", Params={"Bucket": os.environ["AUDIO_BUCKET"], "Key": key}, ExpiresIn=MEDIA_URL_SECONDS)


def upload_media(data, mime_type, filename):
    """Store the file where Twilio can fetch it; returns the S3 key, used as the media id."""
    safe = "".join(ch for ch in filename if ch.isalnum() or ch in ".-_") or "file"
    key = f"{OUT_PREFIX}{uuid.uuid4().hex}/{safe}"
    try:
        _s3_client().put_object(Bucket=os.environ["AUDIO_BUCKET"], Key=key, Body=data, ContentType=mime_type)
    except Exception as exc:  # noqa: BLE001
        raise _error(f"could not store media for Twilio ({type(exc).__name__})") from None
    return key


def send_text(to, text):
    return _send(to, text)


def send_audio(to, media_id, voice=False):
    return _send(to, media_url=_media_url(media_id), kind="audio")


def send_image(to, media_id, caption=""):
    return _send(to, caption, media_url=_media_url(media_id), kind="image")


def send_location_request(to, body):
    raise _error("Twilio's sandbox has no location button")


def send_template(to, name, language, body_params):
    raise _error("templates are not set up on Twilio")


def send_buttons(to, body, buttons, image_id=None):
    """A picture card: the picture, with each choice's number and title under it."""
    from whatsapp import menus  # noqa: PLC0415

    lines = [f"*{menus.number_for(bid)}*  {title}" for bid, title in buttons if menus.number_for(bid) is not None]
    caption = "\n".join(lines + ([body] if body else []))
    if image_id:
        return send_image(to, image_id, caption)
    return send_text(to, caption)


def send_list(to, body, button, sections):
    """A list as numbered text: 'body', then each section with '7  row' lines."""
    from whatsapp import menus  # noqa: PLC0415

    parts = [body]
    for title, rows in sections:
        lines = []
        for row in rows:
            number = menus.number_for(row[0])
            if number is not None:
                lines.append(f"*{number}*  {row[1]}")
        if lines:
            parts.append(("*" + title + "*\n" if title else "") + "\n".join(lines))
    return send_text(to, "\n\n".join(parts))


def mark_read(message_id):
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download_media(media_url, max_bytes=16 * 1024 * 1024):
    """Fetch a farmer's voice note. Twilio wants Basic auth and answers with a
    redirect to the file, which is fetched without our credentials."""
    if not str(media_url).startswith(f"{API_HOST}/"):
        raise _error("media URL is not on api.twilio.com")
    _, auth = _auth_header()
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(urllib.request.Request(media_url, headers={"Authorization": auth}),
                         timeout=TIMEOUT_SECONDS) as response:
            data, mime = response.read(max_bytes + 1), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location") if exc.code in (301, 302, 303, 307, 308) else None
        if not location or not location.startswith("https://"):
            raise _error(f"Twilio media {exc.code}") from None
        try:
            with urllib.request.urlopen(location, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - https only
                data, mime = response.read(max_bytes + 1), response.headers.get("Content-Type", "")
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            raise _error(f"media download failed ({type(err).__name__})") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise _error(f"Twilio unreachable: {exc}") from None
    if len(data) > max_bytes:
        raise _error("Media file is too large")
    return data, mime
