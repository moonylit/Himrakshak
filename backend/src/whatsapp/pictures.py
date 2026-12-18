"""Crop picture buttons, so a farmer who can't read picks the crop by its picture.

Each main crop goes out as its own WhatsApp message: the picture on top and one
button under it. More crops come in a list after them, and its last-but-one row
opens a second list with fruit orchards and the rest. WhatsApp lets a list hold
10 rows, so two lists keep every crop one or two taps away. Typing or saying
the crop still works (flow.py), so nothing here is the only way in.

The pictures ship with the Lambda (images/*.jpg, drawn by
scripts/draw_crop_pictures.py). Each is uploaded to WhatsApp once per Lambda
container and the media id reused; WhatsApp keeps uploaded media for 30 days.
"""
import logging
import time
from pathlib import Path

from whatsapp import crops, graph

logger = logging.getLogger()

IMAGES = Path(__file__).resolve().parent / "images"
CHOICE_PREFIX = "crop:"
MEDIA_TTL_SECONDS = 24 * 3600  # well inside WhatsApp's 30 days

# The main frost-sensitive winter crops of north India, each with its own picture:
# the crops the ICAR, IMD and agromet frost advisories name (see README).
# (crop, button title <= 20 chars, card text)
CARDS = [
    ("wheat", "🌾 गेहूँ", "गेहूँ (Wheat)"),
    ("potato", "🥔 आलू", "आलू (Potato)"),
    ("mustard", "🌼 सरसों", "सरसों (Mustard)"),
    ("chickpea", "🌿 चना", "चना (Gram / Chickpea)"),
    ("peas", "🌱 मटर", "मटर (Peas)"),
    ("tomato", "🍅 टमाटर", "टमाटर (Tomato)"),
    ("vegetables", "🥬 सब्ज़ी", "दूसरी सब्ज़ियाँ (Vegetables)"),
]

OTHER_CHOICE = CHOICE_PREFIX + "other"  # "my crop isn't here": the farmer types or says it
MORE_CHOICE = CHOICE_PREFIX + "more"    # opens the second list
OTHER_ROW = (OTHER_CHOICE, "कोई और फ़सल")

# First list, sent after the cards. Each list holds at most 10 rows.
MORE_LIST = [
    ("सब्ज़ियाँ", ["cauliflower", "cabbage", "brinjal", "chilli", "onion", "garlic"]),
    ("दाल और अनाज", ["lentil", "barley"]),
]
# Second list, opened by the MORE_CHOICE row: fruit orchards and the rest.
FRUIT_LIST = [
    ("फल के बाग़", ["banana", "papaya", "mango", "guava", "citrus", "apple"]),
    ("और", ["rajma", "spinach"]),
]


def _rows(crop_list):
    return [(choice_id(c), crops.crop_hi(c)) for c in crop_list]


def _description(sections):
    names = [crops.crop_hi(c).split(" /")[0] for _, cs in sections for c in cs]
    return ", ".join(names)

_media = {}  # crop -> (media_id, uploaded_at)


def choice_id(crop):
    return CHOICE_PREFIX + crop


def crop_from_choice(choice):
    """'crop:potato' -> 'potato'; anything else -> None."""
    choice = str(choice or "")
    if not choice.startswith(CHOICE_PREFIX):
        return None
    crop = choice[len(CHOICE_PREFIX):]
    return crop if crop in crops.CROP_WORDS else None


def image_id(crop, now=None):
    """WhatsApp media id for a crop's picture, uploading it if needed. None on failure."""
    now = now if now is not None else time.time()
    cached = _media.get(crop)
    if cached and now - cached[1] < MEDIA_TTL_SECONDS:
        return cached[0]
    try:
        data = (IMAGES / f"{crop}.jpg").read_bytes()
        media_id = graph.upload_media(data, "image/jpeg", f"{crop}.jpg")
    except (OSError, graph.GraphError) as exc:
        logger.warning("crop picture upload failed crop=%s (%s)", crop, exc)
        return None
    _media[crop] = (media_id, now)
    return media_id


def send_crop_cards(wa_id):
    """Send the picture cards and the list of other crops. Returns how many went out."""
    sent = 0
    for crop, title, text in CARDS:
        try:
            graph.send_buttons(wa_id, text, [(choice_id(crop), title)], image_id=image_id(crop))
            sent += 1
        except graph.GraphError as exc:
            logger.warning("crop card failed crop=%s (%s)", crop, exc)
    sections = [(title, _rows(cs)) for title, cs in MORE_LIST]
    sections.append(("और", [(MORE_CHOICE, "फल और बाक़ी फ़सलें", _description(FRUIT_LIST)), OTHER_ROW]))
    try:
        graph.send_list(wa_id, "कोई और फ़सल है? नीचे का बटन दबाकर चुनिए।", "दूसरी फ़सल", sections)
        sent += 1
    except graph.GraphError as exc:
        logger.warning("more crops list failed (%s)", exc)
    return sent


def send_fruit_list(wa_id):
    """The second list: fruit orchards and the remaining crops. True if it went out."""
    sections = [(title, _rows(cs)) for title, cs in FRUIT_LIST]
    sections[-1] = (sections[-1][0], sections[-1][1] + [OTHER_ROW])
    try:
        graph.send_list(wa_id, "आपकी फ़सल या बाग़ कौन-सा है? नीचे का बटन दबाकर चुनिए।", "फ़सल चुनिए", sections)
        return True
    except graph.GraphError as exc:
        logger.warning("fruit list failed (%s)", exc)
        return False


def all_crops():
    """Every crop a farmer can pick by tapping, in the order they see them."""
    return ([c for c, _, _ in CARDS] + [c for _, cs in MORE_LIST for c in cs]
            + [c for _, cs in FRUIT_LIST for c in cs])
