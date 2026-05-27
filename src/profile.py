"""Adaptive driver profile — 5 dimensions on a 0-10 scale, neutral at 5.

Each feedback event adjusts the relevant dimensions by a small delta
(clamped to a per-event maximum) and accumulates over time.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


# Each dimension carries a stable internal id (used in JSON) plus
# user-facing labels for display.
DIMENSIONS = [
    {"id": "speed_preference", "display_name": "Driving Speed",      "low": "calm",      "high": "brisk"},
    {"id": "eco_vs_flow",      "display_name": "Driving Style",      "low": "smooth",    "high": "decisive"},
    {"id": "anticipation",     "display_name": "Heads-up Timing",    "low": "last-min",  "high": "early"},
    {"id": "tor_firmness",     "display_name": "Takeover Pacing",    "low": "gentle",    "high": "urgent"},
    {"id": "hmi_verbosity",    "display_name": "Information Detail", "low": "minimal",   "high": "rich"},
]

PROFILE_DIMENSIONS = [d["id"] for d in DIMENSIONS]
DIMENSION_META = {d["id"]: d for d in DIMENSIONS}

NEUTRAL = 5.0
MIN_VAL = 0.0
MAX_VAL = 10.0


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _empty_profile() -> dict[str, Any]:
    return {
        "created_at": _now(),
        "updated_at": _now(),
        "dimensions": {dim: NEUTRAL for dim in PROFILE_DIMENSIONS},
        "history": [],
    }


def load_profile(path: Path) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        return _empty_profile()
    with open(path, encoding="utf-8") as f:
        profile = json.load(f)
    # Ensure all dimensions exist with the current neutral value
    for dim in PROFILE_DIMENSIONS:
        profile.setdefault("dimensions", {}).setdefault(dim, NEUTRAL)
    profile.setdefault("history", [])
    return profile


def save_profile(profile: dict[str, Any], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    profile["updated_at"] = _now()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)


def apply_adjustments(
    profile: dict[str, Any],
    adjustments: dict[str, float],
    question_id: str,
    transcript: str,
    satisfaction: int | None,
    session_id: str,
    max_adjustment: float = 1.0,
) -> dict[str, dict[str, float]]:
    """Apply adjustments to the profile and append a history entry.

    Each delta is clamped to [-max_adjustment, +max_adjustment] before being
    added, and each dimension value is clamped to [0.0, 10.0] after.

    Returns a dict {dim_id: {before, after, delta, delta_raw}} for changed dims.
    """
    changes: dict[str, dict[str, float]] = {}
    for dim, raw_delta in (adjustments or {}).items():
        if dim not in PROFILE_DIMENSIONS:
            print(f"    [profile] WARN: unknown dimension '{dim}' — ignored")
            continue
        delta = max(-max_adjustment, min(max_adjustment, float(raw_delta)))
        before = profile["dimensions"].get(dim, NEUTRAL)
        after = max(MIN_VAL, min(MAX_VAL, before + delta))
        profile["dimensions"][dim] = round(after, 2)
        changes[dim] = {
            "before": round(before, 2),
            "after": round(after, 2),
            "delta": round(delta, 2),
            "delta_raw": round(float(raw_delta), 2),
        }

    profile["history"].append({
        "timestamp": _now(),
        "session_id": session_id,
        "question_id": question_id,
        "transcript": transcript,
        "satisfaction": satisfaction,
        "adjustments": {k: round(float(v), 2) for k, v in (adjustments or {}).items()},
    })
    return changes


def format_profile_summary(profile: dict[str, Any]) -> str:
    """ASCII bar chart of the current profile state.

    Each dimension shows as a 41-cell axis from 0 to 10 (4 cells per unit).
    '|' marks center (value 5.0); 'X' marks the current value;
    'O' when value equals center exactly.
    """
    lines = []
    width = 41
    center = width // 2  # 20
    for d in DIMENSIONS:
        v = float(profile["dimensions"].get(d["id"], NEUTRAL))
        v_clamped = max(MIN_VAL, min(MAX_VAL, v))
        pos = int(round(v_clamped / MAX_VAL * (width - 1)))
        pos = max(0, min(width - 1, pos))
        bar = ["."] * width
        bar[center] = "|"
        bar[pos] = "X" if pos != center else "O"
        lines.append(
            f"  {d['display_name']:18s}  {d['low']:>9s} [{''.join(bar)}] {d['high']:<9s}  {v:4.1f}/10"
        )
    return "\n".join(lines)
