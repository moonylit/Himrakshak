"""Check Meta's X-Hub-Signature-256 header: HMAC-SHA256 of the raw body with the app secret."""
import hashlib
import hmac


def is_valid(raw_body, header, app_secret):
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    if isinstance(raw_body, str):
        raw_body = raw_body.encode("utf-8")
    expected = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[len("sha256="):].strip().lower())
