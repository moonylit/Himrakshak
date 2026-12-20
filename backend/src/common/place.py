"""Short place names for farms: "Kaza", not "63HC+9XF, Near Kaza Monastery, Kaza, ...".

A location shared on WhatsApp comes with a map label or address that can start
with a plus code or a landmark. Farmers hear and read the village name, so keep
just that: drop plus codes, "Near ..." parts and parts with numbers (house,
ward, PIN), then take the first part that is left.
"""
import re

LIMIT = 30

# Open Location Code ("plus code"), full or short: 8J3G63HC+9XF, 63HC+9XF.
_PLUS_CODE = re.compile(r"^[23456789CFGHJMPQRVWX]{2,8}\+[23456789CFGHJMPQRVWX]{0,3}$", re.IGNORECASE)


def _part(text):
    words = [w for w in text.split() if not _PLUS_CODE.match(w)]
    return " ".join(words).strip(" .-")


def short_place(text, limit=LIMIT):
    """The village or town name from a label, address or typed name ("" if none)."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    parts = [p for p in (_part(p) for p in text.split(",")) if p]
    for part in parts:
        if part.lower().startswith("near ") or any(c.isdigit() for c in part):
            continue
        return part[:limit].strip()
    return parts[0][:limit].strip() if parts else ""
