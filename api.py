"""TrustDrive FastAPI backend.

Start with:
    uvicorn api:app --reload --port 8000
Or simply:
    python api.py
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
PROFILE_PATH = PROJECT_ROOT / "profile.json"
RESULTS_DIR = PROJECT_ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

app = FastAPI(title="TrustDrive API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_groq() -> None:
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail=(
                "GROQ_API_KEY is not set. "
                "Create a .env file with GROQ_API_KEY=your_key "
                "(get a free key at https://console.groq.com/keys)"
            ),
        )


# ── Health ─────────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "groq_key_set": bool(os.getenv("GROQ_API_KEY")),
        "profile_exists": PROFILE_PATH.exists(),
    }


# ── Profile ────────────────────────────────────────────────────────────────────

@app.get("/api/profile")
def get_profile():
    from src.profile import load_profile
    profile = load_profile(PROFILE_PATH)
    return {"profile": profile, "exists": PROFILE_PATH.exists()}


@app.delete("/api/profile")
def delete_profile():
    if PROFILE_PATH.exists():
        PROFILE_PATH.unlink()
        return {"deleted": True}
    return {"deleted": False}


class SaveProfileRequest(BaseModel):
    profile: dict[str, Any]


@app.post("/api/profile/save")
def save_profile_endpoint(req: SaveProfileRequest):
    from src.profile import save_profile
    save_profile(req.profile, PROFILE_PATH)
    return {"saved": True}


# ── Transcription ──────────────────────────────────────────────────────────────

@app.post("/api/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: str = Form("en"),
    whisper_model: str = Form("base"),
):
    from src.transcriber import transcribe

    content = await audio.read()

    # Pick file suffix from MIME type or filename
    ct = (audio.content_type or "").lower()
    if "webm" in ct:
        suffix = ".webm"
    elif "ogg" in ct:
        suffix = ".ogg"
    elif "mp4" in ct or "m4a" in ct:
        suffix = ".mp4"
    elif audio.filename:
        suffix = Path(audio.filename).suffix or ".webm"
    else:
        suffix = ".webm"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        transcript = transcribe(tmp_path, language=language, model_name=whisper_model)
    finally:
        tmp_path.unlink(missing_ok=True)

    return {"transcript": transcript}


# ── Onboarding ─────────────────────────────────────────────────────────────────

@app.get("/api/onboarding/questions")
def get_onboarding_questions():
    path = PROJECT_ROOT / "questions" / "onboarding.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class ScoreRequest(BaseModel):
    question: str
    question_id: str
    satisfaction_rubric: str
    dimension_mappings: list[dict] | None = None
    transcript: str
    profile: dict[str, Any]
    session_id: str
    max_adjustment: float = 2.0


@app.post("/api/onboarding/score")
def score_onboarding(req: ScoreRequest):
    _require_groq()
    from src.scorer import score_response
    from src.profile import apply_adjustments

    scoring = score_response(
        question=req.question,
        satisfaction_rubric=req.satisfaction_rubric,
        dimension_mappings=req.dimension_mappings,
        transcript=req.transcript,
    )
    changes = apply_adjustments(
        profile=req.profile,
        adjustments=scoring.get("adjustments") or {},
        question_id=req.question_id,
        transcript=req.transcript,
        satisfaction=scoring.get("satisfaction"),
        session_id=req.session_id,
        max_adjustment=req.max_adjustment,
    )
    return {"scoring": scoring, "changes": changes, "profile": req.profile}


# ── Proactive ──────────────────────────────────────────────────────────────────

@app.get("/api/proactive/suggest")
def get_proactive_suggestion():
    if not PROFILE_PATH.exists():
        raise HTTPException(
            status_code=400,
            detail="No profile found. Complete onboarding first.",
        )
    from src.proactive import (
        _load_config,
        _spoken_version,
        compute_benefits,
        format_popup,
        select_benefits,
    )
    from src.profile import load_profile

    profile = load_profile(PROFILE_PATH)
    cfg = _load_config()
    all_benefits = compute_benefits(profile, cfg)
    if not all_benefits:
        raise HTTPException(status_code=400, detail="No applicable benefits for this profile.")

    selected_ids = select_benefits(all_benefits, n=1)
    return {
        "popup_text": format_popup(selected_ids, all_benefits, cfg),
        "spoken_text": _spoken_version(selected_ids, all_benefits, cfg),
        "selected_ids": selected_ids,
        "all_benefits": all_benefits,
        "highway_km": cfg["highway_km"],
    }


class ClassifyYesNoRequest(BaseModel):
    transcript: str


@app.post("/api/proactive/classify")
def classify_yes_no(req: ClassifyYesNoRequest):
    _require_groq()
    from src.proactive import classify_yes_no as _classify

    decision, reason = _classify(req.transcript)
    return {"decision": decision, "reason": reason}


# ── Feedback ───────────────────────────────────────────────────────────────────

@app.get("/api/feedback/questions")
def get_feedback_questions():
    path = PROJECT_ROOT / "questions" / "post_drive_feedback.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@app.post("/api/feedback/score")
def score_feedback(req: ScoreRequest):
    _require_groq()
    from src.scorer import score_response
    from src.profile import apply_adjustments

    scoring = score_response(
        question=req.question,
        satisfaction_rubric=req.satisfaction_rubric,
        dimension_mappings=req.dimension_mappings,
        transcript=req.transcript,
    )
    changes = apply_adjustments(
        profile=req.profile,
        adjustments=scoring.get("adjustments") or {},
        question_id=req.question_id,
        transcript=req.transcript,
        satisfaction=scoring.get("satisfaction"),
        session_id=req.session_id,
        max_adjustment=req.max_adjustment,
    )
    return {"scoring": scoring, "changes": changes, "profile": req.profile}


# ── Voice Commands ─────────────────────────────────────────────────────────────

@app.get("/api/voice/intents")
def get_voice_intents():
    path = PROJECT_ROOT / "questions" / "voice_intents.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class ClassifyIntentRequest(BaseModel):
    transcript: str


@app.post("/api/voice/classify")
def classify_voice_intent(req: ClassifyIntentRequest):
    _require_groq()
    from src.voice_commands import classify_intent, execute_intent

    path = PROJECT_ROOT / "questions" / "voice_intents.json"
    with open(path, encoding="utf-8") as f:
        catalog = json.load(f)

    intent_result = classify_intent(req.transcript, catalog)
    confirmation = execute_intent(intent_result, req.transcript)
    return {"intent_result": intent_result, "confirmation": confirmation}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
