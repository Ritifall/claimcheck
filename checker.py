"""
ClaimCheck core: rules first pass -> optional Claude review grounded in ASCI precedents.

Design choice: the rules layer always runs and always explains itself, so the tool works
(and can be evaluated) without an API key. The LLM can only refine a verdict, and must
cite the rule and precedents it relied on.
"""
import json, os
from rules import check_claim, overall_risk, RULESET_VERSION

MODEL = os.environ.get("CLAIMCHECK_MODEL", "claude-haiku-5-5")

SYSTEM = """You review Indian advertising and packaging claims for risk under the ASCI Code
(and FSSAI / CCPA / DMR Act where relevant). You are a pre-screening aid, not a legal opinion.
Rules:
- Judge only the claim text and context given. Do not invent facts about the product.
- Puffery that no consumer would take literally ("tastes amazing") is low risk.
- A claim is risky if it states or implies an objectively checkable fact that needs evidence,
  or falls in a category the law restricts.
- Use the past ASCI decisions provided as precedent when they are genuinely similar; never
  cite a precedent that is not in the list.
Return ONLY JSON with keys: risk ("high"|"medium"|"low"), rule_ids (list, from the candidate
rules or empty), rationale (max 2 sentences, plain English for a brand manager),
evidence_needed (1 sentence), safer_rewrite (one rewritten claim), precedent_ids (list),
confidence (0-1)."""


def _rule_result(claim, hits):
    top = hits[0] if hits else None
    return {
        "claim": claim,
        "risk": overall_risk(hits),
        "rule_ids": [h["id"] for h in hits],
        "rule_names": [h["name"] for h in hits],
        "asci_ref": top["asci"] if top else "",
        "other_ref": top["other"] if top else "",
        "rationale": top["why"] if top else "No common risky claim pattern found. Still check any factual statements.",
        "evidence_needed": top["evidence"] if top else "",
        "safer_rewrite": top["rewrite"] if top else "",
        "precedents": [],
        "confidence": 0.6 if hits else 0.5,
        "source": "rules",
    }


def review(claim, category="FMCG", is_food=False, index=None, use_llm=True, rules=None, rules_version=RULESET_VERSION):
    hits = check_claim(claim, is_food=is_food, rules=rules)
    result = _rule_result(claim, hits)
    result["rules_version"] = rules_version
    if index is not None:
        result["precedents"] = index.search(claim, k=3)

    if not (use_llm and os.environ.get("ANTHROPIC_API_KEY")):
        return result

    import anthropic
    prompt = {
        "claim": claim,
        "category": category,
        "is_food_product": is_food,
        "candidate_rules": [{"id": h["id"], "name": h["name"], "asci": h["asci"], "why": h["why"]} for h in hits],
        "past_asci_decisions": [{"id": p["claim_id"], "claim": p["claim_text"], "outcome": p["asci_outcome"],
                                 "clauses": p.get("code_clauses", "")} for p in result["precedents"]],
    }
    try:
        msg = anthropic.Anthropic().messages.create(
            model=MODEL, max_tokens=500, system=SYSTEM,
            messages=[{"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}])
        text = msg.content[0].text.strip()
        out = json.loads(text[text.find("{"): text.rfind("}") + 1])
    except Exception as e:  # never fail the user: fall back to the rules verdict
        result["llm_error"] = str(e)[:200]
        return result

    keep = set(out.get("precedent_ids", []))
    result.update({
        "risk": out.get("risk", result["risk"]),
        "rule_ids": out.get("rule_ids", result["rule_ids"]),
        "rationale": out.get("rationale", result["rationale"]),
        "evidence_needed": out.get("evidence_needed", result["evidence_needed"]),
        "safer_rewrite": out.get("safer_rewrite", result["safer_rewrite"]),
        "confidence": out.get("confidence", result["confidence"]),
        "precedents": [p for p in result["precedents"] if p["claim_id"] in keep] or result["precedents"],
        "source": "rules+llm",
    })
    return result


def is_flagged(result):
    """Product decision: 'medium' and 'high' both count as flagged (recall over precision)."""
    return result["risk"] in {"high", "medium"}
