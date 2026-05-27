"""Voice recording — captures microphone audio to WAV until ENTER is pressed."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf


SAMPLE_RATE = 16_000  # Whisper expects 16 kHz mono


def record_until_enter(output_path: Path) -> float:
    """Record from the default microphone until the user presses ENTER.

    Returns the duration of the recording in seconds.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    frames: list[np.ndarray] = []

    def callback(indata, _frames, _time, status):
        if status:
            print(f"  [audio status] {status}")
        frames.append(indata.copy())

    print("  Recording... press ENTER to stop.")
    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        callback=callback,
    ):
        input()

    if not frames:
        raise RuntimeError("No audio captured.")

    audio = np.concatenate(frames, axis=0)
    sf.write(str(output_path), audio, SAMPLE_RATE, subtype="PCM_16")
    duration = len(audio) / SAMPLE_RATE
    print(f"  Saved {duration:.1f}s -> {output_path}")
    return duration
