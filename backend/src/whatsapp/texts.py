"""Hindi replies the farmer sees on WhatsApp. Short and simple on purpose."""


def welcome(name, button=True):
    hello = f"नमस्ते {name} जी! " if name else "नमस्ते! "
    return (hello + "मैं हिमरक्षक हूँ। पाला पड़ने से पहले मैं आपको हिंदी में आवाज़ से सलाह भेजूँगा।\n\n"
            + (LOCATION_BUTTON_HINT if button else "शुरू करने के लिए " + LOCATION_PAPERCLIP_HINT))


# Under a location request WhatsApp draws its own "Send location" button.
LOCATION_BUTTON_HINT = "खेत पर खड़े होकर नीचे का बटन दबाइए, लोकेशन अपने-आप आ जाएगी।"
# Text-only fallback, for phones that can't show the button.
LOCATION_PAPERCLIP_HINT = "अपने खेत की लोकेशन भेजिए:\n📎 दबाएँ → Location → खेत की जगह चुनकर भेजें।"

ASK_LOCATION_AGAIN = "पहले अपने खेत की लोकेशन भेजिए। नीचे का बटन दबाइए।"
ASK_LOCATION_AGAIN_TEXT = "पहले अपने खेत की लोकेशन भेजिए: 📎 दबाएँ → Location → भेजें।"
OUTSIDE_INDIA = "यह लोकेशन भारत के बाहर लगती है। कृपया अपने खेत की सही लोकेशन भेजिए।"

# Goes before the crop picture cards (pictures.py).
ASK_CROP = "लोकेशन मिल गई। अब नीचे अपनी फ़सल की तस्वीर देखकर उसके नीचे का बटन दबाइए।"
# Text-only fallback when the picture cards can't be sent.
ASK_CROP_TEXT = ("माफ़ कीजिए, तस्वीरें नहीं भेज पाए।\n"
                 "माइक 🎤 दबाकर बोलिए कि आपकी फ़सल कौन-सी है और गाँव का नाम क्या है।\n"
                 "जैसे: \"मेरी फ़सल आलू है, गाँव मोगा\"।\n"
                 "चाहें तो फ़सल का नाम लिखकर भी भेज सकते हैं।")

ASK_OTHER_CROP = "अपनी फ़सल का नाम लिखकर भेजिए (किसी से लिखवा भी सकते हैं), या माइक 🎤 दबाकर बोलिए।"

LISTENING = "आपकी आवाज़ मिल गई, सुन रहे हैं…"
VOICE_FAILED = "माफ़ कीजिए, आवाज़ साफ़ नहीं सुनाई दी। एक बार फिर बोलिए, या फ़सल का नाम लिखकर भेजिए।"
LOCATION_UPDATED = "खेत की नई लोकेशन सेव हो गई।"
STOPPED = "ठीक है, अब आपको अलर्ट नहीं भेजे जाएँगे। फिर से शुरू करने के लिए START लिखें।"
RESTARTED = "अलर्ट फिर से चालू हो गए। हर शाम 6 बजे मौसम देखा जाएगा।"


def crop_not_understood(heard):
    heard = (heard or "").strip()[:120]
    said = f"हमने सुना: \"{heard}\"\n" if heard else ""
    return (said + "फ़सल का नाम समझ नहीं आया। एक बार फिर बोलिए या लिखिए, जैसे: \"आलू\", \"सरसों\", \"मटर\"।")


def registered(crop_hi, village):
    place = f", गाँव {village}" if village else ""
    return (f"धन्यवाद! आपका खेत जुड़ गया: फ़सल {crop_hi}{place}।\n"
            "हर शाम 6 बजे हम आज रात का मौसम देखेंगे। पाले का खतरा हुआ तो आपको आवाज़ में सलाह भेजेंगे।\n"
            "फ़सल बदलनी हो तो नई वॉइस नोट भेजें। अलर्ट बंद करने के लिए STOP लिखें।")


def status(crop_hi, village):
    place = f" ({crop_hi}, {village})" if village else f" ({crop_hi})"
    return (f"आपका खेत जुड़ा हुआ है{place}। हर शाम 6 बजे मौसम देखा जाता है।\n"
            "फ़सल बदलनी हो तो वॉइस नोट भेजें, जगह बदलनी हो तो नई लोकेशन भेजें।")


def alert_text(name, place, temp_text, lines):
    head = f"⚠️ पाले की चेतावनी\nनमस्ते {name} जी। आज रात {place} में तापमान {temp_text}°C तक गिर सकता है।"
    return "\n".join([head, "", *[f"• {line}" for line in lines]])
