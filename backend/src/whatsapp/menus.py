"""Numbered menus, for a WhatsApp provider with no buttons or lists (Twilio's sandbox).

Every choice a farmer could tap has a fixed number, so a reply such as "5"
means the same thing every time:

    language list   1-10 in the order of i18n.LANGUAGES
    crop menu       1-23 in the order of pictures.all_crops(); 0 is "another crop"

Which list a number belongs to is the menu the farmer was shown last,
stored on their WhatsAppUsers item as "menu".
"""
from whatsapp import i18n, pictures

LANGUAGE = "language"
CROP = "crop"


def _crop_choices():
    return [pictures.choice_id(c) for c in pictures.all_crops()]


def number_for(choice):
    """The number shown next to a choice id, or None."""
    choice = str(choice or "")
    if choice == pictures.OTHER_CHOICE:
        return 0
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
    if not text.isdigit() or len(text) > 2:
        return None
    number = int(text)
    if menu == LANGUAGE:
        return i18n.choice_id(i18n.CODES[number - 1]) if 1 <= number <= len(i18n.CODES) else None
    if menu == CROP:
        if number == 0:
            return pictures.OTHER_CHOICE
        crops = _crop_choices()
        return crops[number - 1] if 1 <= number <= len(crops) else None
    return None
