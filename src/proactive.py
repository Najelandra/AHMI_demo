"""Proactive L3 suggestion — popup with benefits computed from the driver profile.

Flow:
  1. compute_benefits(profile, config) -> all candidate benefits with values
  2. select_benefits(n=3, exclude_recent) -> rotate the displayed list between popups
  3. format_popup(...) -> text + spoken version
  4. TTS speaks + waits for ENTER + records driver reply
  5. classify_yes_no(transcript) -> "yes" | "no" | "unclear" via Groq LLM
"""
from __future__ import annotations

import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any

from litellm import completion

from src.profile import NEUTRAL, load_profile
from src.recorder import record_until_enter
from src.transcriber import transcribe
from src.voice_io import speak


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_PATH = PROJECT_ROOT / "profile.json"
BENEFITS_CONFIG = PROJECT_ROOT / "data" / "benefits_config.json"
RESULTS_DIR = PROJECT_ROOT / "results"

DEFAULT_MODEL = "groq/llama-3.3-70b-versatile"


# Module-level state so consecutive popups within one process pick different benefits
_recently_shown_ids: set[str] = set()


# ----------------------------- helpers -----------------------------

def _hr(char: str = "=", width: int = 78) -> str:
    return char * width


def _load_config() -> dict[str, Any]:
    with open(BENEFITS_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def _user_speed_kmh(profile: dict, cfg: dict) -> float:
    sp = profile["dimensions"].get("speed_preference", NEUTRAL)
    return cfg["user_baseline_speed_kmh"] + (sp - NEUTRAL) * cfg["speed_kmh_per_unit"]


def _user_fuel_l(profile: dict, cfg: dict) -> float:
    ef = profile["dimensions"].get("eco_vs_flow", NEUTRAL)
    return cfg["user_baseline_fuel_l_per_100km"] + (ef - NEUTRAL) * cfg["fuel_l_per_unit"]


# ----------------------------- core logic --------------------------

def compute_benefits(profile: dict, cfg: dict) -> dict[str, dict]:
    """Return all candidate benefits with their computed values and display labels.

    Only includes benefits that are POSITIVE for this profile (e.g., money_saved
    is omitted if the driver is already more fuel-efficient than the system).
    """
    benefits: dict[str, dict] = {}
    km = cfg["highway_km"]
    workdays = cfg["monthly_workdays"]
    sys_speed = cfg["system_avg_speed_kmh"]
    sys_fuel = cfg["system_fuel_l_per_100km"]
    user_speed = _user_speed_kmh(profile, cfg)
    user_fuel = _user_fuel_l(profile, cfg)

    # 1. Time saved per month — only if user is slower than the system
    if user_speed < sys_speed:
        time_diff_per_day_min = (km / user_speed - km / sys_speed) * 60
        time_saved_per_month_min = time_diff_per_day_min * workdays
        benefits["time_saved"] = {
            "value": round(time_saved_per_month_min, 1),
            "label": f"save you about {time_saved_per_month_min:.0f} minutes per month",
        }

    # 2. Free time per month — always positive
    drive_speed = max(user_speed, sys_speed)  # use whichever is higher (whichever shrinks the trip)
    drive_time_per_day_min = km / drive_speed * 60
    drive_time_per_month_min = drive_time_per_day_min * workdays
    drive_time_per_month_h = drive_time_per_month_min / 60
    if drive_time_per_month_h >= 1.0:
        free_label = (
            f"free up about {drive_time_per_month_h:.1f} hours per month "
            f"that you currently spend focused on the road"
        )
    else:
        free_label = (
            f"free up about {drive_time_per_month_min:.0f} minutes per month "
            f"that you currently spend focused on the road"
        )
    benefits["free_time"] = {
        "value": round(drive_time_per_month_min, 1),
        "label": free_label,
    }

    # 3. Money saved per month — only if user uses more fuel than the system
    if user_fuel > sys_fuel:
        fuel_diff_per_day_l = (user_fuel - sys_fuel) * km / 100
        eur_saved_per_month = fuel_diff_per_day_l * cfg["fuel_cost_eur_per_liter"] * workdays
        benefits["money_saved"] = {
            "value": round(eur_saved_per_month, 2),
            "label": f"save approximately {eur_saved_per_month:.2f} euros per month in fuel",
        }

    # 4. Fatigue reduction — always
    benefits["fatigue"] = {
        "value": cfg["fatigue_reduction_pct"],
        "label": f"significantly reduce driving fatigue ({cfg['fatigue_reduction_pct']}% lower mental load)",
    }

    # 5. Accident risk reduction — always
    benefits["safety"] = {
        "value": cfg["accident_risk_reduction_pct"],
        "label": f"lower your accident risk by {cfg['accident_risk_reduction_pct']}% on this highway section",
    }

    return benefits


def select_benefits(
    benefits: dict[str, dict],
    n: int = 3,
    exclude_ids: set[str] | None = None,
) -> list[str]:
    """Pick n benefit IDs to show. Rotates by excluding IDs already shown recently."""
    exclude_ids = exclude_ids or set()
    candidates = [bid for bid in benefits if bid not in exclude_ids]
    if len(candidates) < n:
        # We've already shown most; reset and use the full set
        candidates = list(benefits)
    return random.sample(candidates, min(n, len(candidates)))


def format_popup(
    selected_ids: list[str],
    benefits: dict[str, dict],
    cfg: dict,
) -> str:
    if len(selected_ids) == 1:
        return (
            f"Based on your driving profile, switching to autonomous mode for "
            f"the next {cfg['highway_km']} km of highway would "
            f"{benefits[selected_ids[0]]['label']}.\n\n"
            f"Would you like to activate it now?"
        )
    lines = [
        f"Based on your driving profile, switching to autonomous mode for "
        f"the next {cfg['highway_km']} km of highway would:"
    ]
    for bid in selected_ids:
        lines.append(f"  - {benefits[bid]['label']}")
    lines.append("")
    lines.append("Would you like to activate it now?")
    return "\n".join(lines)


def _spoken_version(selected_ids: list[str], benefits: dict[str, dict], cfg: dict) -> str:
    """Shorter version of the popup for TTS (avoids reading bullet points verbatim)."""
    labels = [benefits[bid]["label"] for bid in selected_ids]
    if len(labels) == 1:
        joined = labels[0]
    elif len(labels) == 2:
        joined = f"{labels[0]}, and {labels[1]}"
    else:
        joined = ", ".join(labels[:-1]) + f", and {labels[-1]}"
    return (
        f"Based on your driving profile, switching to autonomous mode for "
        f"the next {cfg['highway_km']} kilometers would {joined}. "
        f"Would you like to activate it now?"
    )


# ----------------------------- classifier --------------------------

def classify_yes_no(transcript: str) -> tuple[str, str]:
    """Classify a yes/no/unclear answer using Groq. Returns (decision, reason)."""
    if not transcript or not transcript.strip():
        return "unclear", "empty transcript"

    prompt = f"""The driver was asked: "Would you like to activate autonomous mode now?"

Their spoken response (possibly informal, hedged, or off-topic):
"{transcript}"

Classify into exactly one of:
- "yes"     - they accept / agree / want to activate
- "no"      - they decline / refuse / not now / maybe later
- "unclear" - genuinely ambiguous, off-topic, or you cannot tell

Examples:
  "Sure, let's do it"  -> yes
  "Ok activate it"     -> yes
  "Not now"            -> no
  "Maybe later"        -> no
  "Nah I prefer manual"-> no
  "What did you say?"  -> unclear
  "I love bananas"     -> unclear

Return STRICTLY a JSON object: {{"decision": "yes"|"no"|"unclear", "reason": "short justification"}}"""

    response = completion(
        model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content
    try:
        parsed = json.loads(raw)
        return parsed.get("decision", "unclear"), parsed.get("reason", "")
    except json.JSONDecodeError:
        return "unclear", f"could not parse classifier output: {raw[:120]}"


# ----------------------------- main entry --------------------------

def run_proactive_suggestion(
    n_benefits: int = 1,
    whisper_model: str = "base",
    use_tts: bool = True,
) -> dict[str, Any]:
    """Show one proactive L3 popup, listen for the driver's reply, classify it."""
    global _recently_shown_ids

    if not PROFILE_PATH.exists():
        raise RuntimeError(
            "No profile.json yet. Run onboarding first (option [1] from the menu)."
        )

    profile = load_profile(PROFILE_PATH)
    cfg = _load_config()

    all_benefits = compute_benefits(profile, cfg)
    if not all_benefits:
        raise RuntimeError("No applicable benefits for this profile (config issue?)")

    selected_ids = select_benefits(
        all_benefits, n=n_benefits, exclude_ids=_recently_shown_ids
    )
    _recently_shown_ids.update(selected_ids)
    if len(_recently_shown_ids) >= len(all_benefits):
        _recently_shown_ids = set()  # rotation reset

    popup_text = format_popup(selected_ids, all_benefits, cfg)
    spoken_text = _spoken_version(selected_ids, all_benefits, cfg)

    print(_hr("="))
    print("PROACTIVE L3 SUGGESTION")
    print(_hr("="))
    print(popup_text)
    print(_hr("="))

    if use_tts:
        speak(spoken_text)

    # Record reply
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    audio_dir = RESULTS_DIR / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    audio_path = audio_dir / f"{timestamp}_proactive_response.wav"

    input("  Press ENTER to start recording your answer... ")
    print("  Recording... press ENTER to stop.")
    record_until_enter(audio_path)
    transcript = transcribe(audio_path, language="en", model_name=whisper_model)
    print(f"  Transcript: \"{transcript}\"")

    print("  Classifying response...")
    decision, reason = classify_yes_no(transcript)
    print(f"  Decision: {decision.upper()}")
    print(f"  Reason:   {reason}")

    if decision == "yes":
        print("\n  >>> ACTIVATING AUTONOMOUS MODE <<<\n")
        if use_tts:
            speak("Activating autonomous mode. Enjoy the ride.")
    elif decision == "no":
        print("\n  >>> Staying in manual mode <<<\n")
        if use_tts:
            speak("No problem, staying in manual mode.")
    else:
        print("\n  >>> Response unclear — staying in manual mode <<<\n")
        if use_tts:
            speak("Sorry, I didn't catch that. Staying in manual mode for now.")

    result = {
        "timestamp": timestamp,
        "selected_benefit_ids": selected_ids,
        "all_benefits": all_benefits,
        "popup_text": popup_text,
        "transcript": transcript,
        "decision": decision,
        "reason": reason,
        "audio_file": str(audio_path.relative_to(PROJECT_ROOT)),
    }

    # Log
    log_path = RESULTS_DIR / f"proactive_{timestamp}.json"
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"  Log: {log_path.relative_to(PROJECT_ROOT)}\n")

    return result


if __name__ == "__main__":
    run_proactive_suggestion()
