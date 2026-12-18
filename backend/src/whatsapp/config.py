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
"""
import logging
import os
import time

logger = logging.getLogger()

DEFAULT_PREFIX = "/himrakshak/whatsapp"
DEFAULT_GRAPH_VERSION = "v25.0"
CACHE_SECONDS = 300
SECRET_NAMES = ("access-token", "app-secret", "verify-token")

_ssm = None
_cache = {"at": 0.0, "values": {}}


def _ssm_client():
    global _ssm
    if _ssm is None:
        import boto3

        _ssm = boto3.client("ssm")
    return _ssm


def phone_number_id():
    return os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "").strip()


def graph_version():
    return os.environ.get("GRAPH_API_VERSION", "").strip() or DEFAULT_GRAPH_VERSION


def alert_template():
    """Name of a Meta-approved template for alerts outside the 24-hour window, or ''."""
    return os.environ.get("WHATSAPP_ALERT_TEMPLATE", "").strip()


def template_language():
    return os.environ.get("WHATSAPP_TEMPLATE_LANG", "").strip() or "hi"


def _prefix():
    return (os.environ.get("WHATSAPP_SSM_PREFIX", "").strip() or DEFAULT_PREFIX).rstrip("/")


def _load_secrets():
    now = time.monotonic()
    if _cache["values"] and now - _cache["at"] < CACHE_SECONDS:
        return _cache["values"]
    names = [f"{_prefix()}/{n}" for n in SECRET_NAMES]
    values = {}
    try:
        result = _ssm_client().get_parameters(Names=names, WithDecryption=True)
        for param in result.get("Parameters", []):
            values[param["Name"].rsplit("/", 1)[-1]] = param["Value"]
        if result.get("InvalidParameters"):
            logger.warning("WhatsApp secrets missing in SSM: %s", result["InvalidParameters"])
    except Exception as exc:  # noqa: BLE001 - WhatsApp must never break the rest
        logger.warning("could not read WhatsApp secrets (%s: %s)", type(exc).__name__, exc)
    _cache.update(at=now, values=values)
    return values


def secret(name):
    """Return one secret ('access-token', 'app-secret', 'verify-token') or ''."""
    return _load_secrets().get(name, "")


def enabled():
    """True when the phone number id and the access token are both set."""
    return bool(phone_number_id() and secret("access-token"))


def reset_cache():
    """For tests."""
    _cache.update(at=0.0, values={})
