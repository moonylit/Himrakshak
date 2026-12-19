"""WAV to MP3, because WhatsApp doesn't accept WAV and Bhashini returns WAV.

Uses lameenc (Python bindings for the LAME MP3 encoder, from PyPI). If it is
missing or the WAV isn't 16-bit PCM, AudioError is raised and the caller falls
back to the Hindi voice note.
"""
import io
import wave


class AudioError(Exception):
    pass


def wav_to_mp3(wav_bytes, bit_rate=64):
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wav:
            channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
            pcm = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError(f"not a WAV file ({exc})") from None
    if width != 2 or channels not in (1, 2):
        raise AudioError(f"unsupported WAV: {width * 8}-bit, {channels} channels")
    try:
        import lameenc  # noqa: PLC0415
    except ImportError:
        raise AudioError("lameenc is not installed") from None
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(bit_rate)
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return bytes(encoder.encode(pcm) + encoder.flush())
