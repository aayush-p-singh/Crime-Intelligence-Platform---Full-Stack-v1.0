"""Optional, authenticated voice transport. Bounded timeouts and guaranteed temp cleanup."""
import os
import tempfile
from pathlib import Path
import requests
from api_errors import APIError


def provider_key():
    key = os.getenv("GNANI_API_KEY")
    if not key:
        raise APIError("VOICE_UNAVAILABLE", "Voice provider is not configured.", 503)
    return key


def transcribe(audio):
    if audio is None:
        raise APIError("AUDIO_REQUIRED", "An audio upload is required.")
    if audio.mimetype not in {"audio/webm", "audio/wav", "audio/ogg", "video/webm"}:
        raise APIError("INVALID_AUDIO", "Unsupported audio content type.")
    key = provider_key()
    try:
        import av
        with tempfile.TemporaryDirectory(prefix="cip-voice-") as directory:
            source, target = Path(directory) / "input.webm", Path(directory) / "output.wav"
            audio.save(source)
            with av.open(str(source)) as incoming, av.open(str(target), "w", format="wav") as outgoing:
                stream = outgoing.add_stream("pcm_s16le", rate=16000)
                for frame in incoming.decode(audio=0):
                    frame.pts = None
                    for packet in stream.encode(frame):
                        outgoing.mux(packet)
                for packet in stream.encode(None):
                    outgoing.mux(packet)
            with target.open("rb") as stream:
                response = requests.post("https://api.vachana.ai/stt/v3", headers={"X-API-Key-ID": key},
                    files={"audio_file": ("audio.wav", stream, "audio/wav")},
                    data={"language_code": "en-IN", "format": "transcribe"}, timeout=(3, 15))
            response.raise_for_status()
            data = response.json()
            if data.get("success") is not True or not isinstance(data.get("transcript"), str):
                raise ValueError()
            return {"success": True, "transcript": data["transcript"][:2000]}
    except Exception:
        raise APIError("VOICE_PROVIDER_FAILED", "Voice transcription temporarily unavailable.", 503) from None


def synthesize(text):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
        raise APIError("INVALID_TEXT", "Speech text must contain 1–2000 characters.")
    key = provider_key()
    try:
        response = requests.post("https://api.vachana.ai/api/v1/tts/inference", headers={"X-API-Key-ID": key},
            json={"text": text, "voice": "Nalini", "model": "timbre-v2.5", "language": "hi-IN", "speed": 1.0,
                  "audio_config": {"sample_rate": 48000, "num_channels": 1, "sample_width": 2, "encoding": "linear_pcm", "container": "wav"}}, timeout=(3, 15))
        response.raise_for_status()
        if not response.content or len(response.content) > 16 * 1024 * 1024:
            raise ValueError()
        return response.content
    except Exception:
        raise APIError("VOICE_PROVIDER_FAILED", "Voice synthesis temporarily unavailable.", 503) from None
