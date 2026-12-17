"""Fixed Hindi frost advice, used when Bedrock is unavailable or its output
fails validation. Content is limited to standard frost-protection advice:
light evening irrigation, covering nurseries/young plants, smoke at field edges
only where local rules allow, and no spraying/fertiliser during frost.

Every line is simple Hindi and under 15 words.
"""

RISK_LINES = [
    "आज शाम खेत में हल्की सिंचाई करें।",
    "नर्सरी और छोटे पौधों को ढक दें।",
    "पाले के समय दवा या खाद का छिड़काव न करें।",
]

SEVERE_LINES = [
    "आज शाम खेत में हल्की सिंचाई ज़रूर करें।",
    "नर्सरी और छोटे पौधों को रात से पहले ढक दें।",
    "नियम में अनुमति हो, तो खेत की मेड़ पर सावधानी से धुआँ करें।",
]

SAFE_LINES = [
    "आज रात पाले का खतरा नहीं है।",
]

_BY_LEVEL = {
    "risk": RISK_LINES,
    "severe": SEVERE_LINES,
    "safe": SAFE_LINES,
}


def get_fallback_lines(level):
    """Return a fresh list of fallback lines for a level (risk/severe/safe)."""
    try:
        return list(_BY_LEVEL[level])
    except KeyError:
        raise ValueError(f"Unknown level: {level!r}") from None
