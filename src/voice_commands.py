"""In-drive voice commands during L3 autonomous driving.

Loop:
  1. Driver speaks a command
  2. Whisper transcribes
  3. Groq LLM classifies into one of the catalogued intents (with parameters)
  4. System speaks back a confirmation (mock action — actual change happens in the GUI)
  5. Repeat until intent == stop_session OR user types 'q'

The intent catalog lives in questions/voice_intents.json so it can be edited
without touching the code.
"""
from __future__ import annotations

import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any

from litellm import completion

from src.recorder import record_until_enter
from src.transcriber import transcribe
from src.voice_io import speak


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INTENTS_PATH = PROJECT_ROOT / "questions" / "voice_intents.json"
RESULTS_DIR = PROJECT_ROOT / "results"

DEFAULT_MODEL = "groq/llama-3.3-70b-versatile"


# ----------------------------- mock car state ---------------------------

def get_mock_car_state() -> dict[str, Any]:
    """Random-ish state for the system_query responses. Keeps demo feeling alive."""
    return {
        "speed_kmh": random.choice([105, 108, 110, 112, 115]),
        "lane": random.choice(["right", "middle"]),
        "distance_to_car_ahead_m": random.choice([40, 55, 70, 90]),
        "time_to_destination_min": random.choice([12, 18, 25, 33]),
        "current_action": random.choice([
            "maintaining lane and speed",
            "preparing to overtake a slower vehicle",
            "slightly reducing speed to keep safe distance",
            "monitoring an upcoming exit",
        ]),
    }


# ----------------------------- intent classifier ------------------------

def _build_intents_block(catalog: dict) -> str:
    lines = []
    for intent in catalog["intents"]:
        params_text = ""
        if intent.get("parameters"):
            params_text = f" [params: {', '.join(intent['parameters'])}]"
        ex_text = ""
        if intent.get("examples"):
            ex_text = " | examples: " + " / ".join(f'"{e}"' for e in intent["examples"][:3])
        lines.append(f"  - {intent['id']}: {intent['description']}{params_text}{ex_text}")
    return "\n".join(lines)


CLASSIFY_PROMPT = """You are classifying a driver's spoken command issued during autonomous highway driving.

Available intents:
{intents_block}

The driver said: "{transcript}"

Classify into ONE intent. Extract parameters if the intent requires them (temperature_celsius as integer, destination as short text).
If the response is empty, off-topic, or none of the intents fit clearly, use "unknown".

Return STRICTLY a JSON object with this exact shape:
{{
  "intent_id": "<one of the IDs above>",
  "parameters": {{...}},
  "confidence": "high" | "medium" | "low",
  "reasoning": "one short sentence"
}}"""


def classify_intent(transcript: str, catalog: dict) -> dict[str, Any]:
    """Classify a transcript into one of the catalogued intents."""
    if not transcript or not transcript.strip():
        return {
            "intent_id": "unknown",
            "parameters": {},
            "confidence": "low",
            "reasoning": "empty transcript",
        }
    prompt = CLASSIFY_PROMPT.format(
        intents_block=_build_intents_block(catalog),
        transcript=transcript,
    )
    response = completion(
        model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content
    try:
        parsed = json.loads(raw)
        # Defensive defaults
        parsed.setdefault("intent_id", "unknown")
        parsed.setdefault("parameters", {})
        parsed.setdefault("confidence", "low")
        parsed.setdefault("reasoning", "")
        return parsed
    except json.JSONDecodeError:
        return {
            "intent_id": "unknown",
            "parameters": {},
            "confidence": "low",
            "reasoning": f"classifier returned invalid JSON: {raw[:120]}",
        }


# ----------------------------- system query ----------------------------

SYSTEM_QUERY_PROMPT = """You are a polite, concise car HMI assistant during autonomous highway driving.

Current vehicle state:
- Speed: {speed_kmh} km/h
- Lane: {lane}
- Distance to car ahead: {distance_to_car_ahead_m} m
- Time to destination: {time_to_destination_min} min
- Current action: {current_action}

The driver asked: "{transcript}"

Respond naturally in 1-2 SHORT sentences. Don't use technical jargon. Match the driver's tone.
Return ONLY the response text, no JSON, no formatting."""


def generate_system_query_response(transcript: str, car_state: dict) -> str:
    prompt = SYSTEM_QUERY_PROMPT.format(transcript=transcript, **car_state)
    response = completion(
        model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
    )
    return response.choices[0].message.content.strip()


# ----------------------------- intent executor -------------------------

def execute_intent(intent_result: dict[str, Any], transcript: str) -> str:
    """Return a confirmation string to speak back to the driver.

    For deterministic intents, returns a hardcoded template.
    For system_query, generates a dynamic LLM response based on mock car state.
    """
    iid = intent_result.get("intent_id", "unknown")
    params = intent_result.get("parameters") or {}

    if iid == "music_play":
        return "Playing music."
    if iid == "music_pause":
        return "Music paused."
    if iid == "music_next":
        return "Skipping to the next track."
    if iid == "music_previous":
        return "Going back to the previous track."
    if iid == "volume_up":
        return "Volume up."
    if iid == "volume_down":
        return "Volume down."
    if iid == "climate_temp_up":
        return "Increasing the cabin temperature."
    if iid == "climate_temp_down":
        return "Lowering the cabin temperature."
    if iid == "climate_set":
        t = params.get("temperature_celsius")
        if t is not None:
            return f"Setting the cabin temperature to {t} degrees."
        return "Could you tell me which temperature you'd like?"
    if iid == "navigation_home":
        return "Setting the route to home."
    if iid == "navigation_query":
        dest = params.get("destination", "the destination")
        return f"Navigating to {dest}."
    if iid == "system_query":
        car_state = get_mock_car_state()
        intent_result["_mock_car_state"] = car_state
        return generate_system_query_response(transcript, car_state)
    if iid == "stop_session":
        return "Ending voice command session."
    return "Sorry, I didn't catch that. Could you rephrase?"


# ----------------------------- main loop --------------------------------

def _hr(char: str = "-", width: int = 78) -> str:
    return char * width


def run_voice_commands_loop(
    whisper_model: str = "base",
    use_tts: bool = True,
) -> Path:
    """Multi-turn voice command session. Loops until stop_session or 'q' input."""
    with open(INTENTS_PATH, encoding="utf-8") as f:
        catalog = json.load(f)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"voice_cmds_{timestamp}"
    audio_dir = RESULTS_DIR / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    log_entries: list[dict] = []

    print(_hr("="))
    print("IN-DRIVE VOICE COMMANDS")
    print(_hr("="))
    print(f"Available intents: {len(catalog['intents']) - 1}")  # exclude 'unknown'
    print("Speak a command after pressing ENTER. Say 'stop' or 'exit voice mode' to end.")
    print("(Or type 'q' at the prompt to quit instantly.)")
    print(_hr("="))

    if use_tts:
        speak("Voice command mode active. What would you like to do?")

    turn = 0
    while True:
        turn += 1
        prompt_resp = input(f"\n[Turn {turn}] Press ENTER to speak (or type 'q' to quit): ").strip().lower()
        if prompt_resp == "q":
            print("Exiting voice commands session.")
            break

        print("  Recording... press ENTER to stop.")
        audio_path = audio_dir / f"{timestamp}_voice_t{turn:02d}.wav"
        try:
            record_until_enter(audio_path)
        except Exception as e:
            print(f"  [recorder error: {e}; exiting]")
            break

        transcript = transcribe(audio_path, language=catalog.get("language", "en"), model_name=whisper_model)
        print(f"  Transcript: \"{transcript}\"")

        print("  Classifying intent...")
        intent_result = classify_intent(transcript, catalog)
        iid = intent_result.get("intent_id", "unknown")
        params = intent_result.get("parameters") or {}
        confidence = intent_result.get("confidence", "?")
        reasoning = intent_result.get("reasoning", "")

        print(f"  Intent:     {iid}  (confidence: {confidence})")
        if params:
            print(f"  Parameters: {params}")
        print(f"  Reasoning:  {reasoning}")

        confirmation = execute_intent(intent_result, transcript)
        print(f"  System ->   {confirmation}")
        if use_tts:
            speak(confirmation)

        log_entries.append({
            "turn": turn,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "audio_file": str(audio_path.relative_to(PROJECT_ROOT)),
            "transcript": transcript,
            "intent_id": iid,
            "parameters": params,
            "confidence": confidence,
            "reasoning": reasoning,
            "confirmation": confirmation,
            "mock_car_state": intent_result.get("_mock_car_state"),
        })

        if iid == "stop_session":
            break

    out_path = RESULTS_DIR / f"voice_cmds_{timestamp}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "session_id": session_id,
            "timestamp": timestamp,
            "turns": log_entries,
        }, f, indent=2, ensure_ascii=False)

    print(f"\n{_hr('=')}")
    print(f"Session complete. {len(log_entries)} commands processed.")
    print(f"Log: {out_path.relative_to(PROJECT_ROOT)}")
    print(_hr("="))
    return out_path


if __name__ == "__main__":
    run_voice_commands_loop()
