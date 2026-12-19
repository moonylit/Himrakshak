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

from whatsapp import crops, graph, i18n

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
# Section titles are keys into the language files (i18n.py).
MORE_LIST = [
    ("sec_vegetables", ["cauliflower", "cabbage", "brinjal", "chilli", "onion", "garlic"]),
    ("sec_pulses", ["lentil", "barley"]),
]
# Second list, opened by the MORE_CHOICE row: fruit orchards and the rest.
FRUIT_LIST = [
    ("sec_fruit", ["banana", "papaya", "mango", "guava", "citrus", "apple"]),
    ("sec_more", ["rajma", "spinach"]),
]


def _rows(crop_list, lang="hi"):
    return [(choice_id(c), i18n.crop_name(lang, c)) for c in crop_list]


def _description(sections, lang="hi"):
    names = [i18n.crop_name(lang, c).split(" /")[0] for _, cs in sections for c in cs]
    return ", ".join(names)


def _other_row(lang):
    return (OTHER_CHOICE, i18n.t(lang, "row_other"))


def card(crop, title_hi, text_hi, lang="hi"):
    """(button title, card text) for a picture card in the farmer's language.
    The English name stays in brackets, as on the Hindi cards."""
    if i18n.normalize(lang) == "hi":
        return title_hi, text_hi
    emoji = title_hi.split(" ", 1)[0]
    english = text_hi.rsplit("(", 1)[-1].rstrip(")")
    name = i18n.crop_name(lang, crop)
    label = i18n.t(lang, "other_vegetables") if crop == "vegetables" else name
    text = label if i18n.normalize(lang) == "en" else f"{label} ({english})"
    return f"{emoji} {name}"[:20], text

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


MENU_PICTURE = "crop_menu"  # images/crop_menu.jpg: the 7 card pictures numbered 1-7


def send_numbered_menu(wa_id, lang, intro):
    """Where there are no buttons: one picture of the 7 main crops with big numbers
    (captioned with `intro`), then every other crop as a numbered list, 0 for
    "another crop". If the picture can't be sent, the list names crops 1-7 too.
    Returns how many messages went out."""
    sent = 0
    picture = image_id(MENU_PICTURE)
    if picture:
        try:
            graph.send_buttons(wa_id, intro, [], image_id=picture)
            sent += 1
        except graph.GraphError as exc:
            logger.warning("crop menu picture failed (%s)", exc)
    sections = [(i18n.t(lang, key), _rows(cs, lang)) for key, cs in MORE_LIST + FRUIT_LIST]
    sections[-1] = (sections[-1][0], sections[-1][1] + [_other_row(lang)])
    body = i18n.t(lang, "more_body_number")
    if not sent:
        sections.insert(0, ("", [(choice_id(c), card(c, t, x, lang)[0]) for c, t, x in CARDS]))
        body = intro
    try:
        graph.send_list(wa_id, body, i18n.t(lang, "more_button"), sections)
        sent += 1
    except graph.GraphError as exc:
        logger.warning("numbered crop list failed (%s)", exc)
    return sent


def send_crop_cards(wa_id, lang="hi"):
    """Send the picture cards and the list of other crops. Returns how many went out."""
    sent = 0
    for crop, title_hi, text_hi in CARDS:
        title, text = card(crop, title_hi, text_hi, lang)
        try:
            graph.send_buttons(wa_id, text, [(choice_id(crop), title)], image_id=image_id(crop))
            sent += 1
        except graph.GraphError as exc:
            logger.warning("crop card failed crop=%s (%s)", crop, exc)
    sections = [(i18n.t(lang, key), _rows(cs, lang)) for key, cs in MORE_LIST]
    sections.append((i18n.t(lang, "sec_more"), [
        (MORE_CHOICE, i18n.t(lang, "row_more"), _description(FRUIT_LIST, lang)), _other_row(lang)]))
    try:
        graph.send_list(wa_id, i18n.t(lang, "more_body"), i18n.t(lang, "more_button"), sections)
        sent += 1
    except graph.GraphError as exc:
        logger.warning("more crops list failed (%s)", exc)
    return sent


def send_fruit_list(wa_id, lang="hi"):
    """The second list: fruit orchards and the remaining crops. True if it went out."""
    sections = [(i18n.t(lang, key), _rows(cs, lang)) for key, cs in FRUIT_LIST]
    sections[-1] = (sections[-1][0], sections[-1][1] + [_other_row(lang)])
    try:
        graph.send_list(wa_id, i18n.t(lang, "fruit_body"), i18n.t(lang, "fruit_button"), sections)
        return True
    except graph.GraphError as exc:
        logger.warning("fruit list failed (%s)", exc)
        return False


def all_crops():
    """Every crop a farmer can pick by tapping, in the order they see them."""
    return ([c for c, _, _ in CARDS] + [c for _, cs in MORE_LIST for c in cs]
            + [c for _, cs in FRUIT_LIST for c in cs])
