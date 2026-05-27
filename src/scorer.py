"""Scoring via an LLM (default: Groq Llama 3.3) through litellm.

Returns two independent signals per response:
  - satisfaction: integer 1-10 (or null) — how happy the driver is
  - adjustments: dict {dimension: delta} in [-0.4, +0.4] — how to nudge the profile
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from litellm import completion


load_dotenv()

DEFAULT_MODEL = "groq/llama-3.3-70b-versatile"


PROMPT_TEMPLATE = """You are scoring a driver's spoken response to a feedback question after an L3 autonomous driving session.

QUESTION:
{question}

SATISFACTION RUBRIC:
{satisfaction_rubric}

DIMENSION MAPPINGS (how the response should nudge the driver's profile):
{dimension_mappings_block}

DRIVER'S TRANSCRIBED RESPONSE:
"{transcript}"

YOUR JOB — return TWO independent signals:

1. **satisfaction** (1-10 integer, or null): how happy the driver is with the system's behavior. Use the satisfaction rubric.

2. **adjustments**: an object mapping dimension name -> float in [-1.0, +1.0]. The dimension mapping rules below describe each dimension. Two types of mappings:
   - **PRIMARY dimensions**: fire on direct signals (explicit complaint or stated desire for change). Typical magnitude ±0.4 to ±0.6; up to ±1.0 for strong complaints.
   - **SECONDARY / INFERENCE dimensions**: fire AUTOMATICALLY whenever the linked PRIMARY fires, by correlation, with smaller magnitude (max ±0.3). They do NOT require explicit mention by the driver. If the primary signals one direction, the secondary fires in the correlated direction described in its rule.
   - **OMIT** dimensions when the driver endorses the current behavior, or when the response is unrelated to that dimension. Secondaries are omitted when their primary is omitted.

EXAMPLE — driver says "it was too slow, I'd like it quicker":
   Primary (speed_preference): fires +0.6 (driver wants faster).
   Secondary (eco_vs_flow): fires +0.2 by inference (slow speed implies wanting more decisive style).
   Output: {{"speed_preference": 0.6, "eco_vs_flow": 0.2}}

CRITICAL RULES — read carefully:

A. Satisfaction and adjustments are INDEPENDENT axes.
   - "Too slow" -> satisfaction low (3) AND speed_preference +0.7 (push faster)
   - "Too fast" -> satisfaction low (3) AND speed_preference -0.7 (push slower)
   - Same satisfaction, OPPOSITE direction on the profile dimension.

B. **ENDORSEMENT OVERRIDES DESCRIPTION — VERY IMPORTANT.**
   If the driver describes the current behavior (e.g., "it was quick", "it was smooth", "it was urgent") AND ALSO says they LIKE it / approve it / are comfortable with it, the adjustment is **0.0 (omit the dimension)**, regardless of which side of the axis the description names. Do NOT push the profile AWAY from a style the driver explicitly endorses.
   - "It was quick but I like it that way" -> satisfaction 8, NO adjustment to eco_vs_flow
   - "It was urgent and the pace was okay" -> satisfaction 7, NO adjustment to tor_firmness
   - "It was slow and that's how I want it" -> satisfaction 8, NO adjustment to speed_preference
   Only adjust when there's a COMPLAINT or a stated DESIRE FOR CHANGE.

C. USE THE FULL 1-10 RANGE for satisfaction. Default to middle (4-7) when hedged. Reserve 1-2 and 9-10 only for strong, unhedged, fully-elaborated responses.

D. HEDGING reduces BOTH satisfaction extremity AND adjustment magnitude.
   - "a bit slow" (mild complaint) -> satisfaction 4, speed_preference +0.3
   - "painfully slow" (strong complaint) -> satisfaction 2, speed_preference +1.0
   - "for now, not every day" -> conditional rejection -> satisfaction ~5

E. UNELABORATED ENDORSEMENTS/REJECTIONS are NOT extremes.
   - "It was perfect" alone -> satisfaction 8, no adjustments
   - "Perfect, felt natural the whole time" -> satisfaction 9-10, no adjustments
   - "No" alone -> satisfaction 4, no adjustments

F. OFF-TOPIC / EMPTY / INCOMPREHENSIBLE responses -> satisfaction null AND adjustments empty {{}}.

G. Magnitudes typically: mild complaint ±0.3, clear complaint ±0.6, strong complaint ±1.0. Never exceed ±1.0.

Return STRICTLY a JSON object with this exact shape (no markdown fences, no prose):
{{
  "satisfaction": <integer 1-10 or null>,
  "adjustments": {{"dimension_name": <float -1.0 to +1.0>}},
  "reasoning": "<one short sentence — mention whether driver complained or endorsed the current behavior>",
  "key_phrases": ["<short verbatim quote>", "..."]
}}"""


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
        if match:
            text = match.group(1)
    return json.loads(text)


def _build_dimension_mappings_block(mappings: list[dict] | None) -> str:
    if not mappings:
        return "  (none — this question does not affect the profile)"
    lines = []
    for m in mappings:
        lines.append(f"  - {m['dimension']}: {m['rule']}")
    return "\n".join(lines)


def score_response(
    question: str,
    satisfaction_rubric: str,
    dimension_mappings: list[dict] | None,
    transcript: str,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError(
            "GROQ_API_KEY is not set. Create a .env file with GROQ_API_KEY=... "
            "(get a free key at https://console.groq.com/keys)."
        )

    prompt = PROMPT_TEMPLATE.format(
        question=question,
        satisfaction_rubric=satisfaction_rubric,
        dimension_mappings_block=_build_dimension_mappings_block(dimension_mappings),
        transcript=transcript,
    )
    response = completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content
    return _extract_json(content)
