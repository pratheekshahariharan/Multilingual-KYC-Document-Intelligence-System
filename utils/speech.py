"""
speech.py - Speech-to-text input for question answering.

Supports two modes:
  1. Microphone (real-time) via SpeechRecognition + Google Web Speech API
  2. Audio file upload (.wav / .mp3) via SpeechRecognition

Falls back gracefully when no microphone or internet is available.
"""

import os
import tempfile
from typing import Optional, Tuple

try:
    import speech_recognition as sr
    SR_OK = True
except ImportError:
    SR_OK = False

try:
    import whisper as _whisper
    WHISPER_OK = True
except ImportError:
    WHISPER_OK = False

_whisper_model = None   # lazy singleton


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def transcribe_audio_file(audio_path: str, use_whisper: bool = False) -> Tuple[str, str]:
    """
    Transcribe an audio file to text.

    Parameters
    ----------
    audio_path  : Path to the audio file (.wav recommended).
    use_whisper : If True and whisper is installed, use OpenAI Whisper
                  (offline, more accurate). Otherwise use Google Web Speech.

    Returns
    -------
    (transcription, status_message)
    """
    if not os.path.exists(audio_path):
        return "", "Audio file not found."

    if use_whisper and WHISPER_OK:
        return _whisper_transcribe(audio_path)

    if SR_OK:
        return _google_transcribe(audio_path)

    return "", "No speech recognition library available. Install SpeechRecognition or openai-whisper."


def record_from_microphone(timeout: int = 5) -> Tuple[str, str]:
    """
    Record from the default microphone and transcribe.

    Parameters
    ----------
    timeout : Seconds to listen before giving up.

    Returns
    -------
    (transcription, status_message)
    """
    if not SR_OK:
        return "", "SpeechRecognition library not installed. Run: pip install SpeechRecognition"

    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            print(f"[speech] Listening for {timeout}s...")
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=timeout)

        text = recognizer.recognize_google(audio)
        return text, f"✅ Recognised: \"{text}\""

    except sr.WaitTimeoutError:
        return "", "⚠️ No speech detected within the time limit."
    except sr.UnknownValueError:
        return "", "⚠️ Could not understand the audio. Please speak clearly."
    except sr.RequestError as e:
        return "", f"⚠️ Google Speech API error: {e}. Check your internet connection."
    except OSError:
        return "", "⚠️ No microphone detected. Please connect a microphone."


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _google_transcribe(audio_path: str) -> Tuple[str, str]:
    """Use Google Web Speech API via SpeechRecognition."""
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(audio_path) as source:
            audio = recognizer.record(source)
        text = recognizer.recognize_google(audio)
        return text, f"✅ Transcribed: \"{text}\""
    except sr.UnknownValueError:
        return "", "⚠️ Could not understand the audio."
    except sr.RequestError as e:
        return "", f"⚠️ Speech API error: {e}"
    except Exception as e:
        return "", f"⚠️ Error: {e}"


def _whisper_transcribe(audio_path: str) -> Tuple[str, str]:
    """Use OpenAI Whisper (local, offline) for transcription."""
    global _whisper_model
    try:
        if _whisper_model is None:
            print("[speech] Loading Whisper model (first call)...")
            _whisper_model = _whisper.load_model("base")
        result = _whisper_model.transcribe(audio_path)
        text = result.get("text", "").strip()
        return text, f"✅ Whisper transcribed: \"{text}\""
    except Exception as e:
        return "", f"⚠️ Whisper error: {e}"
