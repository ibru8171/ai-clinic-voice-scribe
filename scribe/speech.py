"""Optional voice features (install requirements-voice.txt).

* Speech-to-text runs on this computer with faster-whisper, so consultation audio never
  leaves the clinic. Whisper models handle English, Hindi, Tamil, Arabic, Spanish and
  code-mixed speech.
* Voice notes use gTTS, which sends the patient-sheet text (already free of names) to
  Google's text-to-speech service.
"""
from __future__ import annotations

import importlib.util
import io
import os
import tempfile
from functools import lru_cache
from typing import Optional


def can_listen() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def can_speak() -> bool:
    return importlib.util.find_spec("gtts") is not None


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    return WhisperModel(os.getenv("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")


def transcribe(audio: bytes, suffix: str = ".wav", language: Optional[str] = None) -> Optional[str]:
    """Transcribe audio locally. Returns one line per segment (no speaker labels)."""
    if not can_listen() or not audio:
        return None
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio)
        path = tmp.name
    try:
        segments, _ = _model().transcribe(path, language=language, vad_filter=True)
        return "\n".join(s.text.strip() for s in segments if s.text.strip()) or None
    finally:
        os.unlink(path)


def voice_note(text: str, lang_code: str) -> Optional[bytes]:
    """MP3 bytes for a voice note, or None when gTTS is missing or fails."""
    if not can_speak() or not text.strip():
        return None
    from gtts import gTTS

    buf = io.BytesIO()
    try:
        gTTS(text=text, lang=lang_code).write_to_fp(buf)
    except Exception:
        return None
    return buf.getvalue()
