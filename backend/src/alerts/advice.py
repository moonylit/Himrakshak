"""Step: produce the Hindi recommendation lines for one farm.

risk / severe -> for a crop the agromet advisories cover (crop_advice.py), its
                 three fixed lines, source "advisory". For any other crop,
                 Bedrock Nova Lite rewrites the standard lines; on any error
                 or failed validation we use the standard lines.
safe          -> the single fixed safe line, no Bedrock call ("today or tonight"
                 on the morning run).
Rain and fog lines (weather.py) are added after the frost lines, in Hindi.

A Bedrock problem must never crash the pipeline.
"""
import logging
import os
import re

import boto3
from botocore.config import Config

from alerts import crop_advice, weather
from alerts.fallback_lines import get_fallback_lines
from whatsapp import i18n

logger = logging.getLogger()
logger.setLevel(logging.INFO)

MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "apac.amazon.nova-lite-v1:0")
MAX_WORDS = 14          # "under 15 words"
MIN_DEVANAGARI_RATIO = 0.7
EXPECTED_LINES = 3

_client = None


def _bedrock():
    global _client
    if _client is None:
        _client = boto3.client(
            "bedrock-runtime",
            config=Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 1}),
        )
    return _client


def sanitize_crop(crop):
    """Crop is user-entered text that goes into a prompt: keep letters only."""
    cleaned = re.sub(r"[^\w\s\u0900-\u097F-]", "", str(crop or ""), flags=re.UNICODE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()[:40]
    return cleaned or "farm"


def build_prompt(crop, level):
    tips = "\n".join(get_fallback_lines(level))
    return (
        f"Rewrite only these tips in simple Hindi for a {sanitize_crop(crop)} farmer. "
        "Exactly 3 lines, each under 15 words. Do not add new advice. "
        "Output only the 3 Hindi lines, with no numbering, bullets or extra text.\n\n"
        f"{tips}"
    )


_BULLET = re.compile(r"^\s*(?:[-*•]+|\d+[.)]|[(]?\d+[)])\s*")


def parse_lines(text):
    lines = []
    for raw in str(text).splitlines():
        line = _BULLET.sub("", raw.replace("**", "")).strip()
        if line:
            lines.append(line)
    return lines


def devanagari_ratio(text):
    letters = [ch for ch in text if ch.isalpha()]
    # Combining vowel signs (matras) are category Mc/Mn, not alpha: count them too.
    marks = [ch for ch in text if "\u0900" <= ch <= "\u097F" and not ch.isalpha()
             and ch not in "।॥०१२३४५६७८९"]
    deva = sum(1 for ch in letters if "\u0900" <= ch <= "\u097F") + len(marks)
    total = len(letters) + len(marks)
    return deva / total if total else 0.0


def validate_lines(lines):
    """True when: exactly 3 non-empty lines, mostly Devanagari, each < 15 words."""
    if len(lines) != EXPECTED_LINES:
        return False
    for line in lines:
        if not line.strip():
            return False
        if len(line.split()) > MAX_WORDS:
            return False
        if devanagari_ratio(line) < MIN_DEVANAGARI_RATIO:
            return False
    return True


def ask_bedrock(crop, level):
    response = _bedrock().converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": build_prompt(crop, level)}]}],
        inferenceConfig={"temperature": 0.3, "maxTokens": 250},
    )
    return response["output"]["message"]["content"][0]["text"]


def generate_advice(crop, level):
    """Return (lines, source) where source is 'advisory', 'bedrock' or 'fallback'."""
    if level == "safe":
        return get_fallback_lines("safe"), "fallback"
    advisory = crop_advice.lines_for(crop, level)
    if advisory:
        return advisory, crop_advice.SOURCE
    try:
        lines = parse_lines(ask_bedrock(crop, level))
        if validate_lines(lines):
            return lines, "bedrock"
        logger.warning("Bedrock output failed validation; using fallback lines")
    except Exception as exc:  # noqa: BLE001 - never crash the pipeline
        logger.warning("Bedrock call failed (%s: %s); using fallback lines",
                       type(exc).__name__, exc)
    return get_fallback_lines(level), "fallback"


def handler(event, context=None):
    farm = event
    lines, source = generate_advice(farm.get("crop"), farm["level"])
    if farm["level"] == "safe" and farm.get("slot") == "morning":
        lines = [i18n.t("hi", "safe_day")]
    lines = lines + weather.lines(farm, "hi")
    logger.info("advice farmId=%s level=%s source=%s", farm.get("farmId"), farm["level"], source)
    return {**farm, "textHi": lines, "source": source}
