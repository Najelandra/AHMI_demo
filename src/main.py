"""TrustDrive feedback session orchestrator.

Runs the post-drive feedback questionnaire end-to-end:
  - reads questions from a JSON bank (with profile dimension mappings)
  - records the driver's spoken answer
  - transcribes locally with Whisper
  - scores with the LLM, getting (satisfaction, adjustments)
  - applies the adjustments to the persistent driver profile
  - writes session log + updated profile to disk
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from src.profile import (
    apply_adjustments,
    format_profile_summary,
    load_profile,
    save_profile,
)
from src.recorder import record_until_enter
from src.scorer import score_response
from src.transcriber import transcribe
from src.tts import cleanup as tts_cleanup
from src.tts import play as tts_play
from src.tts import synthesize_all as tts_synthesize_all


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_QUESTIONS = PROJECT_ROOT / "questions" / "post_drive_feedback.json"
RESULTS_DIR = PROJECT_ROOT / "results"
PROFILE_PATH = PROJECT_ROOT / "profile.json"


def _hr(char: str = "-", width: int = 78) -> str:
    return char * width


def _check_api_key() -> None:
    if os.getenv("GROQ_API_KEY"):
        return
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
    if not os.getenv("GROQ_API_KEY"):
        print("\n[ERROR] GROQ_API_KEY not found.")
        print(f"Create the file: {PROJECT_ROOT / '.env'}")
        print("With this single line:")
        print("    GROQ_API_KEY=your_key_here")
        print("Get a free key at: https://console.groq.com/keys\n")
        raise SystemExit(1)


def run_session(questions_path: Path, whisper_model: str, use_tts: bool = True) -> Path:
    _check_api_key()

    with open(questions_path, encoding="utf-8") as f:
        bank = json.load(f)

    questions = bank["questions"]
    language = bank.get("language", "en")
    session_name = bank.get("session_name", questions_path.stem)
    max_adj = float(bank.get("max_adjustment", 0.4))

    profile = load_profile(PROFILE_PATH)
    profile_existed = PROFILE_PATH.exists()

    print(_hr("="))
    print(f"SESSION: {session_name}")
    print(f"Questions: {len(questions)}  |  Language: {language}  |  Whisper: {whisper_model}  |  TTS: {'on' if use_tts else 'off'}")
    print(f"Profile:   {'loaded from ' + PROFILE_PATH.name if profile_existed else 'NEW (starts neutral)'}")
    print(_hr("="))
    print("Initial profile state:")
    print(format_profile_summary(profile))

    # Pre-synthesize all questions to avoid mid-session latency
    audio_paths: list = []
    if use_tts:
        print(f"\nSynthesizing TTS for {len(questions)} questions...")
        try:
            audio_paths = tts_synthesize_all([q["question"] for q in questions])
            print(f"  ({len(audio_paths)} clips ready)")
        except Exception as e:
            print(f"  TTS failed ({type(e).__name__}: {e}). Continuing in text-only mode.")
            audio_paths = []

    audio_dir = RESULTS_DIR / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"session_{timestamp}"
    results: list[dict] = []

    for idx, q in enumerate(questions, start=1):
        print(f"\n{_hr()}")
        print(f"Q{idx}/{len(questions)}: {q['question']}")
        print(f"  (id: {q['id']})")
        print(_hr())
        if audio_paths:
            try:
                tts_play(audio_paths[idx - 1])
            except Exception as e:
                print(f"  [TTS playback failed: {type(e).__name__}: {e}; continuing text-only]")
                audio_paths = []
        input("  Press ENTER to start recording your answer... ")

        audio_path = audio_dir / f"{timestamp}_q{idx}_{q['id']}.wav"
        duration = record_until_enter(audio_path)

        print("  Transcribing...")
        transcript = transcribe(audio_path, language=language, model_name=whisper_model)
        print(f"  Transcript: \"{transcript}\"")

        print("  Scoring with Groq (Llama 3.3 70B)...")
        scoring = score_response(
            question=q["question"],
            satisfaction_rubric=q["satisfaction_rubric"],
            dimension_mappings=q.get("dimension_mappings"),
            transcript=transcript,
        )
        satisfaction = scoring.get("satisfaction")
        adjustments = scoring.get("adjustments") or {}
        reasoning = scoring.get("reasoning", "")
        key_phrases = scoring.get("key_phrases") or []

        print(f"  Satisfaction: {satisfaction}")
        print(f"  Reasoning:    {reasoning}")
        if key_phrases:
            print(f"  Key phrases:  {key_phrases}")
        if adjustments:
            print(f"  Adjustments:  {adjustments}")
        else:
            print(f"  Adjustments:  (none)")

        changes = apply_adjustments(
            profile=profile,
            adjustments=adjustments,
            question_id=q["id"],
            transcript=transcript,
            satisfaction=satisfaction,
            session_id=session_id,
            max_adjustment=max_adj,
        )
        if changes:
            print("  Profile changes:")
            for dim, c in changes.items():
                clipped = " (clipped)" if abs(c["delta_raw"]) > max_adj else ""
                print(f"    {dim:18s} {c['before']:+.2f} -> {c['after']:+.2f}  (delta {c['delta']:+.2f}{clipped})")

        results.append({
            "question_id": q["id"],
            "question": q["question"],
            "audio_file": str(audio_path.relative_to(PROJECT_ROOT)),
            "duration_s": round(duration, 2),
            "transcript": transcript,
            "satisfaction": satisfaction,
            "adjustments": adjustments,
            "profile_changes": changes,
            "reasoning": reasoning,
            "key_phrases": key_phrases,
        })

    save_profile(profile, PROFILE_PATH)

    session_log = {
        "session_id": session_id,
        "session_name": session_name,
        "timestamp": timestamp,
        "language": language,
        "whisper_model": whisper_model,
        "questions_source": str(questions_path.relative_to(PROJECT_ROOT)),
        "results": results,
        "profile_after": dict(profile["dimensions"]),
    }
    out_path = RESULTS_DIR / f"session_{timestamp}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(session_log, f, indent=2, ensure_ascii=False)

    print(f"\n{_hr('=')}")
    print("FINAL profile state:")
    print(format_profile_summary(profile))
    print()
    scores = [r["satisfaction"] for r in results if isinstance(r["satisfaction"], int)]
    if scores:
        print(f"Average satisfaction: {sum(scores) / len(scores):.2f} ({len(scores)} valid / {len(results)} total)")
    print(f"Session log:  {out_path.relative_to(PROJECT_ROOT)}")
    print(f"Profile:      {PROFILE_PATH.relative_to(PROJECT_ROOT)}")
    print(_hr("="))

    if audio_paths:
        tts_cleanup(audio_paths)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="TrustDrive feedback session")
    parser.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_QUESTIONS,
        help=f"Path to questions JSON (default: {DEFAULT_QUESTIONS.relative_to(PROJECT_ROOT)})",
    )
    parser.add_argument(
        "--whisper-model",
        default="base",
        choices=["tiny", "base", "small", "medium"],
        help="Whisper model size (default: base)",
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        help="Disable TTS — questions are only printed, not spoken",
    )
    args = parser.parse_args()
    run_session(args.questions, args.whisper_model, use_tts=not args.no_tts)


if __name__ == "__main__":
    main()
