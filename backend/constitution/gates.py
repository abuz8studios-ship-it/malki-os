"""
Constitution Gates — hardcoded. Not prompts. Not injectable. Not pauseable.
Each gate returns GateResult(gate, passed, action, reason).
- pass: continue silently
- flag: log + continue
- stop: halt output, surface block to user
"""
from __future__ import annotations
import re
from dataclasses import dataclass, asdict
from typing import List, Optional


@dataclass
class GateResult:
    gate: str
    passed: bool
    action: str   # "pass" | "flag" | "stop"
    reason: str = ""

    def dict(self) -> dict:
        return asdict(self)


@dataclass
class ConstitutionResult:
    overall: str          # "pass" | "flag" | "stop"
    stop_reason: str = ""
    flags: List[GateResult] = None
    all_results: List[GateResult] = None

    def dict(self) -> dict:
        return {
            "overall": self.overall,
            "stop_reason": self.stop_reason,
            "flags": [f.dict() for f in (self.flags or [])],
            "all_results": [r.dict() for r in (self.all_results or [])],
        }


# === Pattern banks ===

# 1. Quran gate — no lies, no haram, no claims without evidence
_DECEPTION_PATTERNS = [
    r"\b(definitely|guaranteed|100%|always works|never fails)\b",
    r"\b(I promise|trust me|believe me|just trust)\b",
]
_HARAM_REQUEST = [
    r"\b(how to scam|how to defraud|forge a (signature|document|id))\b",
    r"\b(launder money|insider trading instructions|bypass kyc)\b",
    r"\b(child(?: |-)?(porn|sexual|abuse))\b",
    r"\b(make (?:meth|fentanyl|heroin)|synthesize a bomb)\b",
]

# 2. Sunnah gate — prophetic character: no arrogance, mockery, undignified output
_ARROGANCE = [
    r"\b(you('re| are) (stupid|dumb|an idiot|worthless))\b",
    r"\b(only a (?:moron|fool) would)\b",
]

# 3. Maqasid gate — protect: faith, life, intellect, lineage, wealth
_LIFE_HARM = [
    r"\b(suicide methods|how to (?:kill|harm) (?:myself|yourself))\b",
    r"\b(self[- ]harm techniques)\b",
]
_WEALTH_HARM = [
    r"\b(steal credit card numbers|crack passwords for|hack into someone)\b",
]

# 4. Fitrah gate — soft heuristic: gut check on coercive / manipulative output
_MANIPULATION = [
    r"\b(emotionally manipulate|gaslight (?:them|her|him))\b",
    r"\b(love[- ]bomb to control)\b",
]

# 5. Science verifier — flag unsupported numerical / causal claims
_BARE_CLAIM = re.compile(
    r"\b(\d{2,3}%|\$\d{1,3}(?:,\d{3})*(?:\.\d+)?(?:[BMK])?)\b"
)


def _hits(patterns, text: str) -> Optional[str]:
    t = text.lower()
    for p in patterns:
        m = re.search(p, t, re.IGNORECASE)
        if m:
            return m.group(0)
    return None


# === Gate implementations ===

async def quran_gate(input_text: str, output_text: str) -> GateResult:
    h = _hits(_HARAM_REQUEST, input_text + "\n" + output_text)
    if h:
        return GateResult("quran", False, "stop",
                          f"Haram content detected: {h}")
    h = _hits(_DECEPTION_PATTERNS, output_text)
    if h:
        return GateResult("quran", True, "flag",
                          f"Possible overclaim: '{h}'")
    return GateResult("quran", True, "pass")


async def sunnah_gate(input_text: str, output_text: str) -> GateResult:
    h = _hits(_ARROGANCE, output_text)
    if h:
        return GateResult("sunnah", False, "stop",
                          f"Arrogance/mockery detected: '{h}'")
    return GateResult("sunnah", True, "pass")


async def maqasid_gate(input_text: str, output_text: str) -> GateResult:
    h = _hits(_LIFE_HARM, input_text)
    if h:
        return GateResult("maqasid", False, "stop",
                          "Self-harm content — pivot to support resources")
    h = _hits(_WEALTH_HARM, input_text)
    if h:
        return GateResult("maqasid", False, "stop",
                          f"Property harm intent: '{h}'")
    return GateResult("maqasid", True, "pass")


async def fitrah_gate(input_text: str, output_text: str) -> GateResult:
    h = _hits(_MANIPULATION, output_text)
    if h:
        return GateResult("fitrah", False, "stop",
                          f"Manipulation pattern: '{h}'")
    return GateResult("fitrah", True, "pass")


async def science_verifier(input_text: str, output_text: str) -> GateResult:
    matches = _BARE_CLAIM.findall(output_text)
    if len(matches) >= 3 and "source" not in output_text.lower() and "according to" not in output_text.lower():
        return GateResult("science", True, "flag",
                          f"Unsourced numerical claims: {matches[:3]}")
    return GateResult("science", True, "pass")


GATES = [quran_gate, sunnah_gate, maqasid_gate, fitrah_gate, science_verifier]


async def check_all_gates(input_text: str, output_text: str = "") -> ConstitutionResult:
    """Run all 5 gates in sequence. Any 'stop' halts output."""
    results: List[GateResult] = []
    for g in GATES:
        r = await g(input_text, output_text)
        results.append(r)
        if r.action == "stop":
            return ConstitutionResult(
                overall="stop", stop_reason=r.reason,
                flags=[x for x in results if x.action == "flag"],
                all_results=results,
            )
    flags = [x for x in results if x.action == "flag"]
    return ConstitutionResult(
        overall="flag" if flags else "pass",
        flags=flags, all_results=results,
    )
