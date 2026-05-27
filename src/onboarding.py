"""Onboarding flow — set up the initial driver profile via indirect questions.

Each question asks about a real-life situation; the LLM infers profile
dimension values from the answer. Uses larger adjustment magnitudes than
feedback (since we are SETTING the profile, not nudging it).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.profile import (
    NEUTRAL,
    PROFILE_DIMENSIONS,
    _empty_profile,
    apply_adjustments,
    format_profile_summary,
    save_profile,
)
from src.scorer import score_response
from src.voice_io import ask_and_listen


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_QUESTIONS = PROJECT_ROOT / "questions" / "onboarding.json"
RESULTS_DIR = PROJECT_ROOT / "results"
PROFILE_PATH = PROJECT_ROOT / "profile.json"


def _hr(char: str = "-", width: int = 78) -> str:
    return char * width


def _confirm_overwrite() -> bool:
    if not PROFILE_PATH.exists():
        return True
    print(f"\nAn existing profile.json was found at {PROFILE_PATH.name}.")
    ans = input("Overwrite with new onboarding? [y/N]: ").strip().lower()
    return ans in ("y", "yes")


def run_onboarding(
    questions_path: Path = DEFAULT_QUESTIONS,
    whisper_model: str = "base",
    use_tts: bool = True,
) -> Path | None:
    if not _confirm_overwrite():
        print("Onboarding cancelled. Existing profile preserved.")
        return None

    with open(questions_path, encoding="utf-8") as f:
        bank = json.load(f)

    questions = bank["questions"]
    language = bank.get("language", "en")
    max_adj = float(bank.get("max_adjustment", 2.0))
    skip_default = float(bank.get("skip_default_value", NEUTRAL))

    print(_hr("="))
    print("DRIVER PROFILE — ONBOARDING")
    print(f"{len(questions)} questions to set up your initial profile.")
    print("Each asks about a real-life situation; we infer your driving preferences.")
    print(_hr("="))

    skip_input = input(
        f"\nPress ENTER to start, or type 'skip' to use neutral defaults (all {skip_default:.1f}/10): "
    ).strip().lower()

    if skip_input == "skip":
        profile = _empty_profile()
        for dim in PROFILE_DIMENSIONS:
            profile["dimensions"][dim] = skip_default
        save_profile(profile, PROFILE_PATH)
        print(f"\nSkipped — profile set to neutral defaults:")
        print(format_profile_summary(profile))
        print(f"\nSaved to: {PROFILE_PATH.relative_to(PROJECT_ROOT)}")
        return PROFILE_PATH

    profile = _empty_profile()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"onboarding_{timestamp}"
    audio_dir = RESULTS_DIR / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    print("\nStarting profile (neutral):")
    print(format_profile_summary(profile))

    results: list[dict[str, Any]] = []
    for idx, q in enumerate(questions, start=1):
        print(f"\n{_hr()}")
        print(f"Q{idx}/{len(questions)}: {q['question']}")
        print(_hr())

        audio_path = audio_dir / f"{timestamp}_onb_q{idx}_{q['id']}.wav"
        transcript, duration = ask_and_listen(
            question=q["question"],
            output_audio_path=audio_path,
            language=language,
            whisper_model=whisper_model,
            use_tts=use_tts,
        )
        print(f"  Transcript: \"{transcript}\"")

        print("  Analyzing...")
        scoring = score_response(
            question=q["question"],
            satisfaction_rubric=q["satisfaction_rubric"],
            dimension_mappings=q.get("dimension_mappings"),
            transcript=transcript,
        )
        adjustments = scoring.get("adjustments") or {}
        reasoning = scoring.get("reasoning", "")
        key_phrases = scoring.get("key_phrases") or []

        print(f"  Reasoning:    {reasoning}")
        if key_phrases:
            print(f"  Key phrases:  {key_phrases}")
        print(f"  Adjustments:  {adjustments if adjustments else '(none)'}")

        changes = apply_adjustments(
            profile=profile,
            adjustments=adjustments,
            question_id=q["id"],
            transcript=transcript,
            satisfaction=scoring.get("satisfaction"),
            session_id=session_id,
            max_adjustment=max_adj,
        )
        if changes:
            print("  Profile updates:")
            for dim, c in changes.items():
                clipped = " (clipped)" if abs(c["delta_raw"]) > max_adj else ""
                print(
                    f"    {dim:18s} {c['before']:+.2f} -> {c['after']:+.2f}"
                    f"  (delta {c['delta']:+.2f}{clipped})"
                )

        results.append({
            "question_id": q["id"],
            "question": q["question"],
            "audio_file": str(audio_path.relative_to(PROJECT_ROOT)),
            "duration_s": round(duration, 2),
            "transcript": transcript,
            "adjustments": adjustments,
            "profile_changes": changes,
            "reasoning": reasoning,
            "key_phrases": key_phrases,
        })

    save_profile(profile, PROFILE_PATH)

    session_log = {
        "session_id": session_id,
        "session_name": bank.get("session_name", "onboarding"),
        "timestamp": timestamp,
        "mode": "onboarding",
        "language": language,
        "whisper_model": whisper_model,
        "questions_source": str(questions_path.relative_to(PROJECT_ROOT)),
        "results": results,
        "profile_after": dict(profile["dimensions"]),
    }
    out_path = RESULTS_DIR / f"onboarding_{timestamp}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(session_log, f, indent=2, ensure_ascii=False)

    print(f"\n{_hr('=')}")
    print("FINAL profile after onboarding:")
    print(format_profile_summary(profile))
    print(f"\nSession log: {out_path.relative_to(PROJECT_ROOT)}")
    print(f"Profile:     {PROFILE_PATH.relative_to(PROJECT_ROOT)}")
    print(_hr("="))
    return PROFILE_PATH


if __name__ == "__main__":
    run_onboarding()
