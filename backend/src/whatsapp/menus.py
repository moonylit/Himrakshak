"""Numbered menus, for a WhatsApp provider with no buttons or lists (Twilio's sandbox).

Every choice a farmer could tap has a fixed number, so a reply such as "5"
means the same thing every time:

    language list   1-10 in the order of i18n.LANGUAGES
    crop groups     1-4 in the order of pictures.GROUPS; 0 is "another crop"
    crop menu       1-23 in the order of pictures.all_crops(); 0 is "another crop",
                    "#" goes back to the groups

Which list a number belongs to is the menu the farmer was shown last,
stored on their WhatsAppUsers item as "menu".
"""
from whatsapp import i18n, pictures

LANGUAGE = "language"
CROP_GROUP = "crop_group"
CROP = "crop"
BACK = "#"


def _crop_choices():
    return [pictures.choice_id(c) for c in pictures.all_crops()]


def number_for(choice):
    """The number shown next to a choice id, or None."""
    choice = str(choice or "")
    if choice == pictures.OTHER_CHOICE:
        return 0
    if choice.startswith(pictures.GROUP_PREFIX):
        groups = [pictures.group_choice_id(g) for g, _, _ in pictures.GROUPS]
        return groups.index(choice) + 1 if choice in groups else None
    if choice.startswith(i18n.CHOICE_PREFIX):
        codes = [i18n.choice_id(code) for code in i18n.CODES]
        return codes.index(choice) + 1 if choice in codes else None
    crops = _crop_choices()
    return crops.index(choice) + 1 if choice in crops else None


def is_number(text):
    return str(text or "").strip().rstrip(".)").isdigit()


def choice_for(text, menu):
    """'5' after the crop menu -> 'crop:chickpea'; anything else -> None."""
    text = str(text or "").strip().rstrip(".)")
    if text == BACK and menu in (CROP, CROP_GROUP):
        return pictures.BACK_CHOICE
    if not text.isdigit() or len(text) > 2:
        return None
    number = int(text)
    if menu == CROP_GROUP:
        if number == 0:
            return pictures.OTHER_CHOICE
        groups = pictures.GROUPS
        return pictures.group_choice_id(groups[number - 1][0]) if 1 <= number <= len(groups) else None
    if menu == LANGUAGE:
        return i18n.choice_id(i18n.CODES[number - 1]) if 1 <= number <= len(i18n.CODES) else None
    if menu == CROP:
        if number == 0:
            return pictures.OTHER_CHOICE
        crops = _crop_choices()
        return crops[number - 1] if 1 <= number <= len(crops) else None
    return None
