"""Convenience wrappers around recorder + transcriber + tts.

These are the building blocks every interactive module (onboarding, proactive,
voice_commands, feedback) uses to talk and listen.
"""
from __future__ import annotations

from pathlib import Path

from src.recorder import record_until_enter
from src.transcriber import transcribe as _transcribe
from src.tts import cleanup as tts_cleanup
from src.tts import play as tts_play
from src.tts import synthesize_all as tts_synthesize_all


def speak(text: str) -> None:
    """Speak a single phrase, blocking until done. Falls back to print on failure."""
    print(f"  TTS: \"{text}\"")
    try:
        paths = tts_synthesize_all([text])
        tts_play(paths[0])
        tts_cleanup(paths)
    except Exception as e:
        print(f"  [TTS failed: {type(e).__name__}: {e} -- continuing text-only]")


def record_and_transcribe(
    output_audio_path: Path,
    language: str = "en",
    whisper_model: str = "base",
) -> tuple[str, float]:
    """Block until user presses ENTER to record, then ENTER to stop. Returns (text, duration_s)."""
    duration = record_until_enter(output_audio_path)
    text = _transcribe(output_audio_path, language=language, model_name=whisper_model)
    return text, duration


def ask_and_listen(
    question: str,
    output_audio_path: Path,
    language: str = "en",
    whisper_model: str = "base",
    use_tts: bool = True,
) -> tuple[str, float]:
    """Speak the question then capture and transcribe the user's spoken answer."""
    if use_tts:
        speak(question)
    input("  Press ENTER to start recording your answer... ")
    print("  Recording... press ENTER to stop.")
    text, duration = record_and_transcribe(
        output_audio_path,
        language=language,
        whisper_model=whisper_model,
    )
    return text, duration
