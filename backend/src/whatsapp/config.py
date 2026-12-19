"""WhatsApp Cloud API settings.

Non-secret values come from environment variables set in template.yaml.
The three secrets live in SSM Parameter Store as SecureString parameters
(never in Git or in the template):

    {prefix}/access-token   Meta access token for the WhatsApp Cloud API
    {prefix}/app-secret     Meta app secret, used to check webhook signatures
    {prefix}/verify-token   any string you choose; Meta echoes it when you
                            register the webhook

The prefix defaults to /himrakshak/whatsapp. Values are cached for 5 minutes,
so a renewed access token is picked up without a redeploy.

Messages go through one of two providers, chosen by WHATSAPP_PROVIDER:

    twilio (default)  Twilio's WhatsApp Sandbox (twilio.py). Its secrets are
                      {TWILIO_SSM_PREFIX}/account-sid and /auth-token,
                      default prefix /himrakshak/twilio.
    meta              Meta's WhatsApp Cloud API directly (graph.py), with the
                      three secrets above. Kept for when the business is verified.
"""
import logging
import os
import time

logger = logging.getLogger()

DEFAULT_PREFIX = "/himrakshak/whatsapp"
DEFAULT_GRAPH_VERSION = "v25.0"
CACHE_SECONDS = 300
SECRET_NAMES = ("access-token", "app-secret", "verify-token")
TWILIO_DEFAULT_PREFIX = "/himrakshak/twilio"
TWILIO_SECRET_NAMES = ("account-sid", "auth-token")
TWILIO_SANDBOX_FROM = "whatsapp:+14155238886"

_ssm = None
_cache = {"at": 0.0, "values": {}}
_twilio_cache = {"at": 0.0, "values": {}}


def _ssm_client():
    global _ssm
    if _ssm is None:
        import boto3

        _ssm = boto3.client("ssm")
    return _ssm


def provider():
    """'twilio' (the default) or 'meta'."""
    value = os.environ.get("WHATSAPP_PROVIDER", "").strip().lower()
    return value if value in ("twilio", "meta") else "twilio"


def numbered_menus():
    """True when the provider has no buttons or lists, so menus go as numbered text."""
    return provider() == "twilio"


def twilio_from():
    """The sender, e.g. 'whatsapp:+14155238886' (Twilio's sandbox number)."""
    value = os.environ.get("TWILIO_WHATSAPP_FROM", "").strip() or TWILIO_SANDBOX_FROM
    return value if value.startswith("whatsapp:") else f"whatsapp:{value}"


def phone_number_id():
    return os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "").strip()


def graph_version():
    return os.environ.get("GRAPH_API_VERSION", "").strip() or DEFAULT_GRAPH_VERSION


def alert_template():
    """Name of a Meta-approved template for alerts outside the 24-hour window, or ''.
    Twilio's sandbox can't send our templates, so it is always '' there."""
    if provider() != "meta":
        return ""
    return os.environ.get("WHATSAPP_ALERT_TEMPLATE", "").strip()


def template_language():
    return os.environ.get("WHATSAPP_TEMPLATE_LANG", "").strip() or "hi"


def _prefix():
    return (os.environ.get("WHATSAPP_SSM_PREFIX", "").strip() or DEFAULT_PREFIX).rstrip("/")


def _twilio_prefix():
    return (os.environ.get("TWILIO_SSM_PREFIX", "").strip() or TWILIO_DEFAULT_PREFIX).rstrip("/")


def _load(prefix, names, cache):
    now = time.monotonic()
    if cache["values"] and now - cache["at"] < CACHE_SECONDS:
        return cache["values"]
    names = [f"{prefix}/{n}" for n in names]
    values = {}
    try:
        result = _ssm_client().get_parameters(Names=names, WithDecryption=True)
        for param in result.get("Parameters", []):
            values[param["Name"].rsplit("/", 1)[-1]] = param["Value"]
        if result.get("InvalidParameters"):
            logger.warning("WhatsApp secrets missing in SSM: %s", result["InvalidParameters"])
    except Exception as exc:  # noqa: BLE001 - WhatsApp must never break the rest
        logger.warning("could not read WhatsApp secrets (%s: %s)", type(exc).__name__, exc)
    cache.update(at=now, values=values)
    return values


def _load_secrets():
    return _load(_prefix(), SECRET_NAMES, _cache)


def secret(name):
    """Return one Meta secret ('access-token', 'app-secret', 'verify-token') or ''."""
    return _load_secrets().get(name, "")


def twilio_secret(name):
    """Return one Twilio secret ('account-sid', 'auth-token') or ''."""
    return _load(_twilio_prefix(), TWILIO_SECRET_NAMES, _twilio_cache).get(name, "")


def enabled():
    """True when the chosen provider has what it needs to send."""
    if provider() == "twilio":
        return bool(twilio_secret("account-sid") and twilio_secret("auth-token"))
    return bool(phone_number_id() and secret("access-token"))


def reset_cache():
    """For tests."""
    _cache.update(at=0.0, values={})
    _twilio_cache.update(at=0.0, values={})
