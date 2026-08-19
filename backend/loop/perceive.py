"""Step 1: PERCEIVE — classify input. Rule-based, free, fast."""
from __future__ import annotations
import re
from dataclasses import dataclass


@dataclass
class Perception:
    type: str
    moral_weight: str
    urgency: int
    complexity: int
    requires_search: bool = False


_GREETING = re.compile(r"^(hi|hello|hey|salam|salaam|assalam|good (morning|evening|afternoon))[\s,.!]*$", re.I)
_CODE_LITERAL = re.compile(r"```|\bdef\s+\w+|\bclass\s+\w+|\bimport\s+\w+|SELECT\s+|UPDATE\s+", re.I)
_CODE_INTENT = re.compile(
    r"\b(write|generate|build|make|create|fix|debug|refactor)\s+"
    r"(?:a |the |an |me )?"
    r"(?:python|js|javascript|typescript|ts|rust|go|java|sql|bash|shell|html|css)?\s*"
    r"(?:function|class|component|method|script|query|module|file|app|api|endpoint|hook|test|code)s?\b",
    re.I)
_CMD = re.compile(r"^(open|close|delete|read|run|launch|start|stop|kill|find|list|deploy)\s", re.I)
_ANALYSIS = re.compile(r"\b(analy[sz]e|breakdown|compare|evaluate|assess|review|audit)\b", re.I)
_PLANNING = re.compile(r"\b(plan|roadmap|strategy|sequence|prioriti[sz]e|schedule)\b", re.I)
_CREATIVE = re.compile(r"\b(draft|compose|brainstorm|imagine|poem)\b", re.I)
_CLIENT = re.compile(r"\b(client|customer|investor|board|exec|press|legal letter|contract)\b", re.I)
_HIGH_MORAL = re.compile(r"\b(money|payment|invest|debt|legal|medical|relationship|family|kids|child|halal|haram|islam|allah|prophet)\b", re.I)
_URGENT = re.compile(r"\b(urgent|asap|now|immediately|emergency|critical)\b", re.I)
_SEARCH = re.compile(r"\b(latest|today|news|current|right now|trending|when did|who is)\b", re.I)
_MULTI_INTENT = re.compile(r"\b(and|then|also|plus|while|after|before)\b", re.I)


def _is_code(text: str) -> bool:
    return bool(_CODE_LITERAL.search(text) or _CODE_INTENT.search(text))


async def perceive(user_input: str) -> Perception:
    text = user_input.strip()
    n = len(text)

    if _GREETING.match(text) or n < 6:
        return Perception(type="greeting", moral_weight="low", urgency=1, complexity=1)

    if _is_code(text):
        ttype = "code"
    elif _CMD.search(text):
        ttype = "command"
    elif _ANALYSIS.search(text):
        ttype = "analysis"
    elif _PLANNING.search(text):
        ttype = "planning"
    elif _CREATIVE.search(text):
        ttype = "creative"
    elif _CLIENT.search(text):
        ttype = "client"
    else:
        ttype = "question"

    moral = "high" if _HIGH_MORAL.search(text) else "low"
    urgency = 9 if _URGENT.search(text) else min(10, 3 + (n // 200))
    words = len(text.split())
    complexity = 1
    if words > 15: complexity += 1
    if words > 30: complexity += 2
    if words > 60: complexity += 2
    if words > 100: complexity += 2
    if _is_code(text): complexity += 2
    if ttype in ("analysis", "planning"): complexity += 2
    multi_hits = len(_MULTI_INTENT.findall(text))
    if multi_hits >= 2: complexity += 1
    if multi_hits >= 4: complexity += 1
    if "?" in text and " and " in text.lower(): complexity += 1
    complexity = min(10, complexity)

    return Perception(type=ttype, moral_weight=moral, urgency=urgency,
                      complexity=complexity,
                      requires_search=bool(_SEARCH.search(text)))
