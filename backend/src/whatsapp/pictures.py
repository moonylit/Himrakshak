"""Crop picture buttons, so a farmer who can't read picks the crop by its picture.

Each main crop goes out as its own WhatsApp message: the picture on top and one
button under it. More crops come in a list after them, and its last-but-one row
opens a second list with fruit orchards and the rest. WhatsApp lets a list hold
10 rows, so two lists keep every crop one or two taps away. Typing or saying
the crop still works (flow.py), so nothing here is the only way in.

The pictures ship with the Lambda (images/*.jpg, built from freely licensed
photos by scripts/build_crop_pictures.py; sources in assets/crop_photos/CREDITS.md). Each is uploaded to WhatsApp once per Lambda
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


def has_picture(name):
    """True if images/<name>.jpg ships with the Lambda."""
    return (IMAGES / f"{name}.jpg").is_file()


def image_id(crop, now=None):
    """WhatsApp media id for a crop's picture, uploading it if needed. None on failure."""
    now = now if now is not None else time.time()
    cached = _media.get(crop)
    if cached and now - cached[1] < MEDIA_TTL_SECONDS:
        return cached[0]
    if not has_picture(crop):
        return None  # no photo for this one yet: its numbered text list goes alone
    try:
        data = (IMAGES / f"{crop}.jpg").read_bytes()
        media_id = graph.upload_media(data, "image/jpeg", f"{crop}.jpg")
    except (OSError, graph.GraphError) as exc:
        logger.warning("crop picture upload failed crop=%s (%s)", crop, exc)
        return None
    _media[crop] = (media_id, now)
    return media_id


# Where there are no buttons (Twilio's sandbox) the crop is picked in two steps,
# so no picture holds more than a few crops: first the farmer sends the number
# of a group (images/crop_groups.jpg), then the number of their crop from that
# group's photo grid (images/crop_group_<group>.jpg). Crop numbers stay the
# fixed numbers of menus.py at both steps, so any crop's number works anywhere.
# (group, title key in the language files, crops in it)
GROUPS = [
    ("main", "sec_main", [c for c, _, _ in CARDS]),
    ("vegetables", "sec_vegetables", ["cauliflower", "cabbage", "brinjal", "chilli", "onion", "garlic", "spinach"]),
    ("pulses", "sec_pulses", ["lentil", "barley", "rajma"]),
    ("fruit", "sec_fruit", ["banana", "papaya", "mango", "guava", "citrus", "apple"]),
]
GROUP_PREFIX = "group:"
BACK_CHOICE = GROUP_PREFIX + "back"  # "#": show the groups again
GROUPS_PICTURE = "crop_groups"


def group_choice_id(group):
    return GROUP_PREFIX + group


def group_from_choice(choice):
    """'group:fruit' -> 'fruit'; 'group:back' -> 'back'; anything else -> None."""
    choice = str(choice or "")
    if choice == BACK_CHOICE:
        return "back"
    name = choice[len(GROUP_PREFIX):] if choice.startswith(GROUP_PREFIX) else ""
    return name if name in {g for g, _, _ in GROUPS} else None


def _group_crop_title(crop, lang):
    return i18n.t(lang, "other_vegetables") if crop == "vegetables" else i18n.crop_name(lang, crop)


def send_group_menu(wa_id, lang, intro):
    """Step 1: the picture of the crop groups, captioned with each group's
    number and name, 0 for "another crop", then `intro`. True if it went out
    (as text alone if the picture can't be had)."""
    rows = [(group_choice_id(g), i18n.t(lang, key)) for g, key, _ in GROUPS] + [_other_row(lang)]
    try:
        graph.send_buttons(wa_id, intro, rows, image_id=image_id(GROUPS_PICTURE))
        return True
    except graph.GraphError as exc:
        logger.warning("crop group menu failed (%s)", exc)
        return False


def send_group_crops(wa_id, lang, group):
    """Step 2: one group's photo grid, captioned with each crop's number and
    name, 0 for "another crop" and how to go back. True if it went out."""
    crops_in = next(cs for g, _, cs in GROUPS if g == group)
    rows = [(choice_id(c), _group_crop_title(c, lang)) for c in crops_in] + [_other_row(lang)]
    try:
        graph.send_buttons(wa_id, i18n.t(lang, "group_crop_body"), rows,
                           image_id=image_id(f"crop_group_{group}"))
        return True
    except graph.GraphError as exc:
        logger.warning("crop group %s failed (%s)", group, exc)
        return False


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
