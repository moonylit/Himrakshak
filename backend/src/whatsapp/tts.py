"""One place that turns text into a WhatsApp voice message, in the farmer's language.

  hi  Amazon Polly, Kajal (hi-IN), OGG/Opus, sent as a voice note
  en  Amazon Polly, Kajal (en-IN), OGG/Opus, sent as a voice note
  bn mr te ta gu kn pa or   Bhashini TTS (WAV), turned into MP3, sent as an audio file

Raises on any failure; callers send the Hindi voice note instead.
"""
from whatsapp import audio, bhashini

POLLY_LANGUAGES = {"hi": "hi-IN", "en": "en-IN"}


def synthesize(text, lang):
    """Return (bytes, mime type, file name, is_voice_note)."""
    if lang in POLLY_LANGUAGES:
        from whatsapp import deliver  # noqa: PLC0415 - deliver also imports this module

        return (deliver.speak(text, language_code=POLLY_LANGUAGES[lang]),
                "audio/ogg", "himrakshak-voice.ogg", True)
    wav = bhashini.tts(text, lang)
    return audio.wav_to_mp3(wav), "audio/mpeg", "himrakshak-voice.mp3", False
