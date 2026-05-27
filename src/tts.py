"""Text-to-speech using Microsoft Edge neural voices via edge-tts.

Free, high quality, no API key — just needs internet.
Audio is synthesized to temp MP3 files and played with playsound.
"""
from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

import edge_tts
from playsound import playsound


DEFAULT_VOICE = "en-US-AriaNeural"
# Other voices worth trying:
#   en-US-JennyNeural   - female, warm assistant
#   en-US-GuyNeural     - male, friendly
#   en-GB-LibbyNeural   - British female
#   en-GB-RyanNeural    - British male
#   it-IT-IsabellaNeural - Italian female (if you switch language)


async def _synth_one(text: str, voice: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(out_path))


async def _synth_all_async(texts: list[str], voice: str) -> list[Path]:
    paths: list[Path] = []
    for text in texts:
        fd, name = tempfile.mkstemp(suffix=".mp3", prefix="trustdrive_tts_")
        os.close(fd)
        path = Path(name)
        await _synth_one(text, voice, path)
        paths.append(path)
    return paths


def synthesize_all(texts: list[str], voice: str = DEFAULT_VOICE) -> list[Path]:
    """Pre-synthesize all texts to MP3 files. Returns paths in same order."""
    return asyncio.run(_synth_all_async(texts, voice))


def play(path: Path) -> None:
    """Play an MP3 file, blocking until done."""
    playsound(str(path))


def cleanup(paths: list[Path]) -> None:
    """Delete the temp MP3 files. Silent on errors (Windows file locks)."""
    for p in paths:
        try:
            Path(p).unlink()
        except OSError:
            pass
