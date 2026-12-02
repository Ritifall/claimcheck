"""
Drift check: compare NEW copy (an ad, an Amazon listing, a creator caption) against the
APPROVED claims in the register.

Why: the most common way an approved claim becomes a violation is not a new claim —
it's an old one, reworded by an agency, seller or creator who drops a qualifier
("up to 90%" -> "90%") or adds an absolute ("natural" -> "100% natural").

One engine, several jobs: the same function powers the drift check on ad copy and the
e-commerce listing check. (A useful PM habit: reuse one capability across features.)
"""
import re
from difflib import SequenceMatcher

from checker import review
from register import list_claims, normalise

# Words that soften a claim. Dropping one makes the claim stronger than what was approved.
QUALIFIERS = ["up to", "helps", "help", "may", "can help", "with regular use", "in lab tests", "*",
              "as part of", "supports", "in a survey", "surveyed", "source:"]
# Words that make a claim absolute. Adding one makes it stronger than what was approved.
ABSOLUTES = ["100%", "completely", "totally", "guaranteed", "guarantee", "permanent", "permanently",
             "always", "never", "all ", "every", "best", "no. 1", "no.1", "#1", "number one",
             "clinically proven", "scientifically proven", "instantly", "cure", "cures", "zero", "only"]


def split_claims(copy):
    """Break copy into candidate claims: lines, bullets and sentences."""
    protected = re.sub(r"\b(No|no|Dr|dr|vs|approx)\.", r"\1§", copy)   # don't split "No. 1" or "Dr."
    parts = re.split(r"[\n••|]+|(?<=[.!?])\s+(?=[A-Z0-9])", protected)
    parts = [p.replace("§", ".").strip(" -–—:;\t") for p in parts]
    return [p for p in parts if len(p) >= 6]


def similarity(a, b):
    return SequenceMatcher(None, normalise(a), normalise(b)).ratio()


def _numbers(text):
    return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]


def escalations(approved, new):
    """Plain-language list of ways `new` claims more than `approved`."""
    a, n = " " + approved.lower() + " ", " " + new.lower() + " "
    out = ["dropped the footnote marker (*) that points to the evidence" if q == "*" else f"dropped '{q.strip()}'"
           for q in QUALIFIERS if q in a and q not in n]
    out += [f"added '{w.strip()}'" for w in ABSOLUTES if w in n and w not in a]
    na, nn = _numbers(approved), _numbers(new)
    if na and nn and max(nn) > max(na):
        out.append(f"number raised from {max(na):g} to {max(nn):g}")
    return out


def check_copy(con, copy, channel="digital", category="FMCG", is_food=False, match=0.92, near=0.55):
    """Classify every claim-like sentence in the copy against the approved library."""
    approved = list_claims(con, "approved")
    rejected = list_claims(con, "rejected")
    results = []
    for line in split_claims(copy):
        best, score = None, 0.0
        for c in approved:
            s = similarity(line, c["text"])
            if s > score:
                best, score = c, s
        bad = next((r for r in rejected if similarity(line, r["text"]) >= match), None)
        if bad:
            results.append({"text": line, "status": "rejected-claim", "level": "critical",
                            "message": "This wording was rejected by legal.", "claim_id": bad["id"]})
        elif best and score >= match:
            results.append({"text": line, "status": "approved", "level": "ok",
                            "message": "Matches an approved claim.", "claim_id": best["id"]})
        elif best and score >= near:
            esc = escalations(best["text"], line)
            results.append({"text": line, "status": "drifted", "level": "critical" if esc else "warning",
                            "message": ("Stronger than the approved wording: " + "; ".join(esc)) if esc
                                       else "Reworded version of an approved claim; confirm meaning is unchanged.",
                            "approved_text": best["text"], "claim_id": best["id"], "similarity": round(score, 2)})
        else:
            r = review(line, category=category, is_food=is_food, use_llm=False)
            if r["risk"] == "low":
                results.append({"text": line, "status": "no-claim", "level": "ok",
                                "message": "No risky claim pattern found."})
            else:
                results.append({"text": line, "status": "new-claim", "level": "critical" if r["risk"] == "high" else "warning",
                                "message": f"New {r['risk']}-risk claim not in your library: {r['rule_names'][0]}.",
                                "rule": r["rule_names"][0], "safer_rewrite": r["safer_rewrite"]})
    return results


def check_listing(con, title, bullets, description="", category="FMCG", is_food=False):
    """E-commerce listing check: the same drift engine, pointed at a marketplace listing."""
    copy = "\n".join([title] + [b for b in bullets if b] + ([description] if description else []))
    return check_copy(con, copy, channel="ecommerce", category=category, is_food=is_food)
