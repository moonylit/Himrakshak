"""Find the crop and the village in what the farmer said or typed.

Works on Amazon Transcribe's hi-IN output (Devanagari) and on typed Hindi,
Hinglish or English, e.g. "मेरी फसल आलू है और गांव मोगा है", "aloo", "Mustard, Hisar".
Crop names typed in the regional languages are matched too: each language's
names come from its translation file (src/i18n), e.g. "உருளைக்கிழங்கு", "ਕਣਕ".
Simple word matching on purpose: no model call, so it works even if Bedrock is off.
"""
import re
import unicodedata

from common.place import short_place

# canonical (stored, English, lowercase) -> words a farmer may use
CROP_WORDS = {
    "potato": ["आलू", "आलु", "aloo", "alu", "aaloo", "potato", "potatoes"],
    "mustard": ["सरसों", "सरसो", "सरसव", "राई", "sarson", "sarso", "mustard"],
    "wheat": ["गेहूं", "गेहूँ", "गेहू", "गेंहू", "गेंहूं", "gehun", "gehu", "gehoon", "wheat"],
    "peas": ["मटर", "matar", "mattar", "peas", "pea"],
    "chickpea": ["चना", "चने", "chana", "chane", "gram", "chickpea", "chickpeas"],
    "tomato": ["टमाटर", "tamatar", "tomato", "tomatoes"],
    "onion": ["प्याज", "प्याज़", "pyaj", "pyaaz", "pyaz", "onion", "onions"],
    "garlic": ["लहसुन", "lahsun", "garlic"],
    "cauliflower": ["फूलगोभी", "गोभी", "phoolgobhi", "gobhi", "cauliflower"],
    "cabbage": ["पत्तागोभी", "बंदगोभी", "bandgobhi", "cabbage"],
    "barley": ["जौ", "jau", "barley"],
    "lentil": ["मसूर", "masoor", "masur", "lentil"],
    "sugarcane": ["गन्ना", "गन्ने", "ganna", "sugarcane"],
    "brinjal": ["बैंगन", "baingan", "brinjal", "eggplant"],
    "chilli": ["मिर्च", "मिर्ची", "mirch", "mirchi", "chilli", "chili"],
    "vegetables": ["सब्जी", "सब्ज़ी", "सब्जियां", "सब्ज़ियाँ", "सब्जियाँ", "sabzi", "sabji", "vegetable", "vegetables"],
    "apple": ["सेब", "seb", "apple", "apples"],
    "spinach": ["पालक", "palak", "spinach"],
    "rajma": ["राजमा", "rajma", "rajmah", "kidney bean", "kidneybean"],
    "banana": ["केला", "केले", "kela", "kele", "banana", "bananas"],
    "papaya": ["पपीता", "पपीते", "papita", "papaya"],
    "mango": ["आम", "aam", "mango", "mangoes"],
    "guava": ["अमरूद", "अमरुद", "amrood", "amrud", "guava"],
    "citrus": ["किन्नू", "kinnow", "kinnu", "नींबू", "nimbu", "lemon", "संतरा", "santra", "orange", "citrus"],
}

CROP_HI = {
    "potato": "आलू", "mustard": "सरसों", "wheat": "गेहूँ", "peas": "मटर", "chickpea": "चना",
    "tomato": "टमाटर", "onion": "प्याज़", "garlic": "लहसुन", "cauliflower": "फूलगोभी",
    "cabbage": "पत्तागोभी", "barley": "जौ", "lentil": "मसूर", "sugarcane": "गन्ना",
    "brinjal": "बैंगन", "chilli": "मिर्च", "vegetables": "सब्ज़ियाँ", "apple": "सेब",
    "spinach": "पालक", "rajma": "राजमा", "banana": "केला", "papaya": "पपीता", "mango": "आम",
    "guava": "अमरूद", "citrus": "किन्नू / नींबू",
}

VILLAGE_WORDS = {"गांव", "गाव", "ग्राम", "गाओं", "गांवा", "village", "gaon", "gaanv", "gaav", "gav", "gaaon"}

# Words that are never a village name.
_STOP = {
    "का", "की", "के", "नाम", "है", "हैं", "हूं", "हूँ", "हु", "मेरा", "मेरी", "मेरे", "हमारा", "हमारी", "हमारे",
    "से", "में", "मे", "और", "फसल", "फ़सल", "खेती", "खेत", "भी", "तो", "जी", "यह", "ये", "वाला", "वाले",
    "पर", "बोल", "रहा", "रही", "रहे", "जिला", "तहसील",
    "my", "is", "name", "of", "the", "and", "from", "in", "crop", "farm", "fasal", "mera", "meri",
    "hai", "ka", "ki", "se", "aur", "naam",
}

# Letters plus the Indic blocks (Devanagari to Malayalam, U+0900-U+0D7F), whose vowel
# signs \w alone would split off, and the zero-width joiners some scripts use.
_TOKEN = re.compile(r"[\w\u0900-\u0D7F\u200c\u200d]+", re.UNICODE)


def normalize(text):
    """Lowercase, NFC, drop nukta and treat chandrabindu as anusvara."""
    text = unicodedata.normalize("NFC", str(text or "")).lower()
    text = unicodedata.normalize("NFD", text).replace("\u093c", "")
    text = unicodedata.normalize("NFC", text)
    return text.replace("\u0901", "\u0902")


def tokens(text):
    return _TOKEN.findall(normalize(text))


def _norm_set(words):
    return {normalize(w) for w in words}


_CROP_INDEX = {}
for _canon, _words in CROP_WORDS.items():
    for _w in _norm_set(_words):
        _CROP_INDEX.setdefault(_w, _canon)


def _index_regional_names():
    """Add each language's crop names from its translation file. Hindi words above win."""
    from whatsapp import i18n  # noqa: PLC0415

    for code in i18n.CODES:
        for canon, name in i18n._load(code)["crops"].items():  # noqa: SLF001
            for part in re.sub(r"\(.*?\)", " ", name).split("/"):
                key = "".join(tokens(part))
                if key:
                    _CROP_INDEX.setdefault(key, canon)


_index_regional_names()
_VILLAGE_KEYS = _norm_set(VILLAGE_WORDS)
_STOP_N = _norm_set(_STOP)


def find_crop(text):
    """Return the canonical crop name, or None."""
    toks = tokens(text)
    # Two-word forms first ("फूल गोभी", "पत्ता गोभी").
    for a, b in zip(toks, toks[1:]):
        if a + b in _CROP_INDEX:
            return _CROP_INDEX[a + b]
    for tok in toks:
        if tok in _CROP_INDEX:
            return _CROP_INDEX[tok]
    return None


def _is_name(tok):
    return tok not in _STOP_N and tok not in _VILLAGE_KEYS and tok not in _CROP_INDEX and not tok.isdigit()


def find_village(text):
    """Return the word after (or before) 'गाँव'/'village', or None."""
    toks = tokens(text)
    for i, tok in enumerate(toks):
        if tok not in _VILLAGE_KEYS:
            continue
        for nxt in toks[i + 1:i + 5]:
            if _is_name(nxt):
                return nxt
        if i > 0 and _is_name(toks[i - 1]):
            return toks[i - 1]
    return None


def crop_hi(crop):
    return CROP_HI.get(crop, crop)


def display_village(village):
    """Title-case Latin village names; leave Devanagari alone."""
    village = short_place(village)
    return village.title() if village.isascii() else village
