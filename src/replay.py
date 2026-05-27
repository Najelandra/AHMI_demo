"""Re-score a previously recorded session without re-recording.

Reads a results/session_*.json, takes the stored transcripts, and runs the
current scoring prompt on each. Prints old vs new satisfaction + adjustments.

Does NOT update the persistent profile.json — replay is for prompt iteration,
not for actually applying feedback. Use a real session for that.

Usage:
    .venv\\Scripts\\python.exe -m src.replay results\\session_20260519_200739.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from src.scorer import score_response


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _hr(char: str = "-", width: int = 78) -> str:
    return char * width


def replay(session_path: Path) -> Path:
    session_path = Path(session_path).resolve()
    with open(session_path, encoding="utf-8") as f:
        session = json.load(f)

    questions_path = PROJECT_ROOT / session["questions_source"]
    with open(questions_path, encoding="utf-8") as f:
        bank = json.load(f)
    rubrics_by_id = {q["id"]: q for q in bank["questions"]}

    new_results = []
    print(_hr("="))
    print(f"RESCORING: {session_path.name}")
    print(f"Questions source: {questions_path.name}")
    print(_hr("="))

    for item in session["results"]:
        qid = item["question_id"]
        q = rubrics_by_id.get(qid)
        if q is None:
            print(f"\n[{qid}] SKIPPED — question id no longer in bank")
            continue
        transcript = item["transcript"]
        # Back-compat: old sessions used "score", new use "satisfaction"
        old_satisfaction = item.get("satisfaction", item.get("score"))
        old_adjustments = item.get("adjustments", {})

        new_scoring = score_response(
            question=q["question"],
            satisfaction_rubric=q.get("satisfaction_rubric", q.get("rubric", "")),
            dimension_mappings=q.get("dimension_mappings"),
            transcript=transcript,
        )
        new_satisfaction = new_scoring.get("satisfaction")
        new_adjustments = new_scoring.get("adjustments") or {}

        sat_changed = old_satisfaction != new_satisfaction
        sat_marker = "  [CHANGED]" if sat_changed else ""
        print(f"\n[{qid}]{sat_marker}")
        print(f"  transcript:        \"{transcript}\"")
        print(f"  old satisfaction:  {old_satisfaction}")
        print(f"  new satisfaction:  {new_satisfaction}")
        print(f"  old adjustments:   {old_adjustments}")
        print(f"  new adjustments:   {new_adjustments}")
        print(f"  reasoning:         {new_scoring.get('reasoning')}")

        new_results.append({
            **item,
            "satisfaction_old": old_satisfaction,
            "adjustments_old": old_adjustments,
            "reasoning_old": item.get("reasoning"),
            "satisfaction": new_satisfaction,
            "adjustments": new_adjustments,
            "reasoning": new_scoring.get("reasoning"),
            "key_phrases": new_scoring.get("key_phrases") or [],
        })

    session["results"] = new_results
    session["rescored_from"] = session_path.name

    out_path = session_path.with_name(session_path.stem + "_rescored.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(session, f, indent=2, ensure_ascii=False)

    scores = [r["satisfaction"] for r in new_results if isinstance(r["satisfaction"], int)]
    print(f"\n{_hr('=')}")
    if scores:
        print(f"Average new satisfaction: {sum(scores) / len(scores):.2f} ({len(scores)} valid / {len(new_results)} total)")
    print(f"Saved -> {out_path.relative_to(PROJECT_ROOT)}")
    print("(profile.json NOT modified — replay is read-only for the profile)")
    print(_hr("="))
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-score a previous session with the current prompt")
    parser.add_argument("session", type=Path, help="Path to results/session_*.json")
    args = parser.parse_args()
    replay(args.session)


if __name__ == "__main__":
    main()
