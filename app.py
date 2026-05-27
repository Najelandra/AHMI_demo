"""TrustDrive top-level menu — pick which prototype phase to run.

Run from project root:
    .venv\\Scripts\\python.exe app.py
"""
from __future__ import annotations

import argparse
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
PROFILE_PATH = PROJECT_ROOT / "profile.json"


MENU = """
==============================================================================
TrustDrive Prototype  -  Demo Menu
==============================================================================
  [1] Onboarding              - set up the initial driver profile
  [2] Proactive L3 suggestion - popup with personalised benefit + voice y/n
  [3] In-drive voice commands - music, climate, navigation, system queries
  [4] Post-drive feedback     - adapt profile based on the drive

  [P] Show current profile
  [R] Reset profile (delete profile.json)
  [Q] Quit
==============================================================================
"""


def show_profile() -> None:
    from src.profile import format_profile_summary, load_profile

    if not PROFILE_PATH.exists():
        print("\nNo profile yet. Run onboarding [1] first, or quit and you can start one.\n")
        return
    profile = load_profile(PROFILE_PATH)
    print("\nCurrent profile:")
    print(format_profile_summary(profile))
    n_history = len(profile.get("history", []))
    print(f"\n  History entries: {n_history}")
    print(f"  Last updated:    {profile.get('updated_at', '?')}\n")


def reset_profile() -> None:
    if PROFILE_PATH.exists():
        confirm = input(f"Delete {PROFILE_PATH.name}? [y/N]: ").strip().lower()
        if confirm in ("y", "yes"):
            PROFILE_PATH.unlink()
            print("Deleted.\n")
        else:
            print("Cancelled.\n")
    else:
        print("\nNo profile.json to delete.\n")


def run_onboarding(use_tts: bool, whisper_model: str) -> None:
    from src.onboarding import run_onboarding as _run
    _run(whisper_model=whisper_model, use_tts=use_tts)


def run_proactive(use_tts: bool, whisper_model: str) -> None:
    from src.proactive import run_proactive_suggestion
    try:
        while True:
            run_proactive_suggestion(
                n_benefits=1,
                use_tts=use_tts,
                whisper_model=whisper_model,
            )
            again = input("Show another popup with a different benefit? [y/N]: ").strip().lower()
            if again not in ("y", "yes"):
                break
    except RuntimeError as e:
        print(f"\nError: {e}\n")


def run_voice_commands(use_tts: bool, whisper_model: str) -> None:
    from src.voice_commands import run_voice_commands_loop
    run_voice_commands_loop(whisper_model=whisper_model, use_tts=use_tts)


def run_feedback(use_tts: bool, whisper_model: str) -> None:
    from src.main import run_session
    questions_path = PROJECT_ROOT / "questions" / "post_drive_feedback.json"
    run_session(questions_path, whisper_model, use_tts=use_tts)


def main() -> None:
    parser = argparse.ArgumentParser(description="TrustDrive top-level menu")
    parser.add_argument("--no-tts", action="store_true", help="Disable TTS globally")
    parser.add_argument(
        "--whisper-model",
        default="base",
        choices=["tiny", "base", "small", "medium"],
        help="Whisper model size (default: base)",
    )
    args = parser.parse_args()
    use_tts = not args.no_tts

    while True:
        print(MENU)
        choice = input("Choice: ").strip().upper()

        if choice in ("Q", "QUIT", "EXIT", ""):
            print("Bye!")
            return
        elif choice == "1":
            run_onboarding(use_tts=use_tts, whisper_model=args.whisper_model)
        elif choice == "2":
            run_proactive(use_tts=use_tts, whisper_model=args.whisper_model)
        elif choice == "3":
            run_voice_commands(use_tts=use_tts, whisper_model=args.whisper_model)
        elif choice == "4":
            run_feedback(use_tts=use_tts, whisper_model=args.whisper_model)
        elif choice == "P":
            show_profile()
        elif choice == "R":
            reset_profile()
        else:
            print(f"Unknown choice: {choice!r}")


if __name__ == "__main__":
    main()
