"""
A DEMO 'new guideline' used only to show how the guideline re-scan works.
It is NOT a real ASCI guideline. When ASCI or FSSAI publish a real one, it gets
written as a rule like this, the rule set version goes up, and the re-scan runs.
"""
from rules import RULES

DEMO_NEW_RULE = {
    "id": "safety-absolute",
    "name": "Safety absolute ('safe for everyone', 'gentle enough for the whole family')",
    "patterns": [r"\bsafe for (all|everyone|everybody|kids|children|the whole family)\b",
                 r"\bgentle enough for\b", r"\b100\s?% safe\b", r"\bsafest\b"],
    "risk": "medium",
    "asci": "DEMO ONLY — stands in for a newly issued guideline",
    "other": "",
    "why": "(Demo) A new guideline treats universal safety promises as claims that need evidence for every user group.",
    "evidence": "Safety data covering the groups named (e.g. children, sensitive teeth).",
    "rewrite": "Suitable for daily use by adults and children over 6 (name the groups your data covers).",
}

NEXT_VERSION = "2026.12-demo"
NEXT_RULES = RULES + [DEMO_NEW_RULE]
