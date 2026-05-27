"""Speech-to-text via local OpenAI Whisper."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import whisper


# "base" (74M) is the sweet spot for CPU: ~5s to transcribe 10s of speech,
# good English accuracy. Bump to "small" (244M) if you want better quality.
DEFAULT_MODEL = "base"


@lru_cache(maxsize=2)
def _load_model(name: str):
    print(f"  Loading Whisper '{name}' model (first run downloads ~150MB)...")
    return whisper.load_model(name)


def transcribe(audio_path: Path, language: str = "en", model_name: str = DEFAULT_MODEL) -> str:
    model = _load_model(model_name)
    result = model.transcribe(
        str(audio_path),
        language=language,
        fp16=False,  # CPU does not support fp16
    )
    return result["text"].strip()
