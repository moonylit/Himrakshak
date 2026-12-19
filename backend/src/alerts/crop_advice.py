"""Crop-specific frost advice in Hindi, taken from published agromet advisories.

Every line below restates a practice that one of these sources names for that
crop or kind of crop (full titles and links in the README):

  CRIDA  ICAR-CRIDA (AICRPAM) with IMD, cold wave and frost advisory, 13 Jan 2023
  IMD    India Meteorological Department, cold wave do's and don'ts for farmers
  GKMS   Gramin Krishi Mausam Sewa bulletin, GBPUAT Pantnagar, 30 Dec 2025
  CPRI   "Frosting effect on potato and its management", Indian Farming (ICAR), 2014

Nothing here is invented: a crop with no group keeps the old path (Bedrock
rewrites the standard lines, or the standard lines go as they are). Each line
is simple Hindi, under 15 words, and says when to do it where the source does.
"""
from alerts.fallback_lines import get_fallback_lines
from whatsapp import i18n
from whatsapp.crops import CROP_HI

SOURCE = "advisory"
THIOUREA = "थायोयूरिया 5 ग्राम को 10 लीटर पानी में घोलकर फ़सल पर छिड़कें।"  # 500 ppm
NO_FEED_NO_DIG = "ठंड में खेत में खाद न डालें, मिट्टी की गुड़ाई न करें।"  # IMD
SMOKE = "नियम में अनुमति हो, तो रात को मेड़ पर सावधानी से धुआँ करें।"  # CRIDA (mustard, Jammu)

# group -> crops, and per level the 3 lines. {crop} becomes the crop's Hindi name.
GROUPS = {
    "cereals": {
        "crops": ["wheat", "barley"],
        "sources": ["CRIDA", "GKMS", "IMD"],
        "risk": [
            "आज शाम {crop} के खेत में हल्की सिंचाई करें।",          # GKMS, CRIDA (HP)
            "पाले के दिनों में हल्की सिंचाई बार-बार करते रहें।",       # CRIDA (HP), IMD
            NO_FEED_NO_DIG,
        ],
        "severe": [
            "आज शाम {crop} के खेत में हल्की सिंचाई ज़रूर करें।",
            "पाला कई रात रहे, तो हल्की सिंचाई बार-बार करते रहें।",
            NO_FEED_NO_DIG,
        ],
    },
    "potato": {
        "crops": ["potato"],
        "sources": ["CPRI", "CRIDA", "IMD"],
        "risk": [
            "आज शाम आलू की नालियों में हल्का पानी लगाएँ।",           # CPRI: furrow irrigation
            "पाले के दिनों में हल्की सिंचाई बार-बार करते रहें।",       # IMD
            NO_FEED_NO_DIG,
        ],
        "severe": [
            "आज शाम आलू की नालियों में हल्का पानी ज़रूर लगाएँ।",
            THIOUREA,                                                   # CRIDA (Jharkhand), IMD
            NO_FEED_NO_DIG,
        ],
    },
    "mustard": {
        "crops": ["mustard"],
        "sources": ["CRIDA", "GKMS", "IMD"],
        "risk": [
            "आज शाम सरसों में हल्की सिंचाई करें, ख़ासकर फूल आने पर।",  # GKMS
            NO_FEED_NO_DIG,
            SMOKE,
        ],
        "severe": [
            "आज शाम सरसों में हल्की सिंचाई ज़रूर करें।",
            THIOUREA,                                                   # CRIDA (Jharkhand), IMD
            SMOKE,
        ],
    },
    "pulses": {
        "crops": ["chickpea", "lentil", "rajma"],
        "sources": ["CRIDA", "GKMS", "IMD"],
        "risk": [
            "आज शाम {crop} के खेत में हल्की सिंचाई करें।",          # GKMS (chickpea, lentil)
            THIOUREA,                                                   # CRIDA, IMD (gram, rajmah)
            NO_FEED_NO_DIG,
        ],
        "severe": [
            "आज शाम {crop} के खेत में हल्की सिंचाई ज़रूर करें।",
            THIOUREA,
            "पाला फिर पड़े, तो 15 दिन बाद यही छिड़काव दोहराएँ।",       # CRIDA (pulses, west UP)
        ],
    },
    "vegetables": {
        "crops": ["tomato", "peas", "cauliflower", "cabbage", "brinjal", "chilli",
                  "spinach", "onion", "garlic", "vegetables"],
        "sources": ["CRIDA", "GKMS", "IMD"],
        "risk": [
            "आज शाम {crop} में हल्की सिंचाई करें।",                  # CRIDA (Haryana, Bihar, Konkan), GKMS
            "पौधों की जड़ों के पास पुआल या घास बिछा दें।",              # CRIDA (Punjab): mulching
            "नर्सरी और छोटे पौधों को रात से पहले घास या पुआल से ढकें।",  # CRIDA (HP)
        ],
        "severe": [
            "आज शाम {crop} में हल्की सिंचाई ज़रूर करें।",
            "नर्सरी और छोटे पौधों को रात से पहले घास या पुआल से ढकें।",
            "पौधों की जड़ों के पास पुआल या घास बिछा दें।",
        ],
    },
    "fruit": {
        "crops": ["banana", "papaya", "mango", "guava", "citrus", "apple"],
        "sources": ["CRIDA", "IMD"],
        "risk": [
            "आज शाम बाग़ में हल्की सिंचाई करें।",                       # CRIDA (Haryana, Bihar, Konkan)
            "छोटे पौधों को रात से पहले पुआल, सरकंडे या बोरी से ढकें।",  # IMD, CRIDA (Vidarbha, Jharkhand)
            "पाले से झुलसी टहनियाँ फ़रवरी के अंत या मार्च की शुरुआत में काटें।",  # IMD
        ],
        "severe": [
            "आज शाम बाग़ में हल्की सिंचाई ज़रूर करें।",
            "छोटे पौधों को रात से पहले पुआल, सरकंडे या बोरी से ढकें।",
            "पाले से झुलसी टहनियाँ फ़रवरी के अंत या मार्च की शुरुआत में काटें।",
        ],
    },
}

# Banana bunches get their own cover (CRIDA, Assam; IMD): it replaces the pruning line.
BANANA_BUNCH = "केले के गुच्छों को छेद वाली पॉलिथीन से ढक दें।"

# Names that read well inside a line ("सब्ज़ियों में", not "सब्ज़ियाँ में").
_IN_LINE = {"vegetables": "सब्ज़ियों", "citrus": "किन्नू, नींबू"}

_GROUP_OF = {crop: name for name, group in GROUPS.items() for crop in group["crops"]}


def covered_crops():
    return list(_GROUP_OF)


def group_of(crop):
    return _GROUP_OF.get(str(crop or "").strip().lower())


def crop_name(crop):
    crop = str(crop or "").strip().lower()
    return _IN_LINE.get(crop) or CROP_HI.get(crop, crop)


def _templates(crop, level):
    group = group_of(crop)
    if group is None or level not in ("risk", "severe"):
        return None
    templates = list(GROUPS[group][level])
    if str(crop).strip().lower() == "banana":
        templates[2] = BANANA_BUNCH
    return templates


def lines_for(crop, level, lang="hi"):
    """Three lines for this crop and level in the farmer's language, or None
    when no advisory covers it. Other languages use the same lines from the
    reviewed translation files (src/i18n), looked up by the Hindi line's key."""
    templates = _templates(crop, level)
    if templates is None:
        return None
    if i18n.normalize(lang) == "hi":
        return [line.format(crop=crop_name(crop)) for line in templates]
    keys = _advice_keys()
    name = i18n.crop_name(lang, crop)
    if i18n.normalize(lang) == "en":
        name = name.lower()
    return [i18n.advice(lang, keys[line], crop=name) for line in templates]


def fallback_lines(level, lang="hi"):
    """The standard lines (fallback_lines.py) in the farmer's language."""
    count = len(get_fallback_lines(level))
    return [i18n.advice(lang, f"fallback_{level}_{i}") for i in range(1, count + 1)]


def _advice_keys():
    """Hindi line -> its key in the translation files."""
    return {text: key for key, text in i18n._load("hi")["advice"].items()}  # noqa: SLF001
