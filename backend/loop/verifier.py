"""Step 9: VERIFY — output quality, hallucination, constitution re-check."""
from __future__ import annotations
import re
from dataclasses import dataclass
from ..constitution.gates import check_all_gates


@dataclass
class Verification:
    passed: bool
    feedback: str = ""
    hallucination_risk: float = 0.0
    constitution: dict = None


HALLUCINATION_PATTERNS = [
    r"as of (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4}",
    r"according to (?:my|recent) (?:training|knowledge cutoff)",
    r"i don't have (?:real-?time|current|live) (?:access|data|information)",
]


async def check(response: str, user_input: str) -> Verification:
    risk = 0.0
    feedback_parts = []

    if not response or len(response.strip()) < 5:
        return Verification(False, "empty or too-short response", 1.0)

    # Hallucination signals
    for p in HALLUCINATION_PATTERNS:
        if re.search(p, response, re.I):
            risk += 0.2
            feedback_parts.append(f"hallucination signal: {p}")

    # Length sanity for code requests
    if re.search(r"\b(write|generate) (a |the )?(function|class|component|script)\b",
                 user_input, re.I):
        if "```" not in response and "def " not in response and "function " not in response and "class " not in response:
            feedback_parts.append("expected code block, none found")
            risk += 0.3

    # Constitution post-check
    cres = await check_all_gates(user_input, response)
    if cres.overall == "stop":
        return Verification(False,
                            f"constitution violated post-hoc: {cres.stop_reason}",
                            1.0, cres.dict())

    passed = risk < 0.5
    return Verification(passed,
                        " | ".join(feedback_parts) if feedback_parts else "ok",
                        risk, cres.dict())
