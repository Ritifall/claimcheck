"""
Documents ClaimCheck v2 hands to other people — generated from the register, never typed by hand.

- Influencer brief kit: the approved claims a creator may use word for word, and what never to say.
- Audit pack: everything about one claim, ready when ASCI or the CCPA asks for substantiation.
- Expert case file: a hard case packaged for ASCI's Advertising Advice service or an expert reviewer.
"""
import datetime as dt
import json

from register import evidence_for, get_claim, history, list_claims, where_used

DISCLAIMER = ("Prepared with ClaimCheck, a pre-screening aid. Not legal advice and not ASCI pre-clearance. "
              "Clause references are at chapter/guideline level; verify against the current ASCI Code Book.")


def influencer_kit(con, brand, product, campaign=""):
    approved = [c for c in list_claims(con, "approved")]
    rejected = list_claims(con, "rejected")
    lines = [f"# Creator brief — {brand} {product}", "",
             f"Campaign: {campaign or '—'} · Generated {dt.date.today().isoformat()}", "",
             "## 1. Always disclose the partnership",
             "Put a clear disclosure label (for example #ad, #collab or #sponsored) at the start of the caption "
             "or on screen, as ASCI's influencer guidelines require. Don't hide it among other hashtags.", "",
             "## 2. Claims you may use — word for word", ""]
    if approved:
        lines += [f"- “{c['text']}”" for c in approved]
    else:
        lines.append("- (No approved claims yet.)")
    lines += ["", "Use these exactly. Don't add “100%”, “guaranteed”, “best”, “No. 1”, “cures”, numbers, or before/after "
              "promises, and don't drop words like “up to” or “helps”.", "",
              "## 3. Never say", ""]
    lines += [f"- “{c['text']}” — rejected by our legal team" for c in rejected] or ["- (None recorded.)"]
    lines += ["- Anything about curing, treating or preventing a disease",
              "- That the product works for everyone or has no side effects", "",
              "## 4. If you want to say something new",
              "Send it to the brand team first. New claims are checked before they are posted.", "", "---", DISCLAIMER]
    return "\n".join(lines)


def _claim_block(con, claim_id):
    c = get_claim(con, claim_id)
    ev = evidence_for(con, claim_id)
    used = where_used(con, claim_id)
    rules = ", ".join(json.loads(c["rule_ids"] or "[]")) or "none"
    out = [f"**Claim:** “{c['text']}”", "",
           f"- Category: {c['category']} · Status: **{c['status']}** · Risk: **{c['risk']}** (rules {c['rules_version']}: {rules})",
           f"- ASCI reference: {c['asci_ref'] or '—'}",
           f"- Why it needs care: {c['rationale']}",
           f"- Evidence needed: {c['evidence_needed'] or '—'}", "", "### Evidence on file", ""]
    out += [f"- {e['title']} ({e['kind']}) — source: {e['source'] or '—'}; valid {e['valid_from'] or '?'} to "
            f"{e['valid_until'] or 'no end date'}" for e in ev] or ["- None on file."]
    out += ["", "### Where it is used", ""]
    out += [f"- {a['name']} ({a['channel']}{', SKU ' + a['sku'] if a['sku'] else ''})" for a in used] or ["- Not linked to any asset."]
    out += ["", "### Decision history", ""]
    out += [f"- {h['at']} · {h['actor']} · {h['action']}{' — ' + h['detail'] if h['detail'] else ''}" for h in history(con, claim_id)]
    return c, out


def audit_pack(con, claim_id):
    c, block = _claim_block(con, claim_id)
    return "\n".join([f"# Substantiation pack — claim #{claim_id}", "",
                      f"Generated {dt.date.today().isoformat()} for a request from ASCI, the CCPA or internal audit.", ""]
                     + block + ["", "---", DISCLAIMER])


def expert_case(con, claim_id, question):
    c, block = _claim_block(con, claim_id)
    return "\n".join([f"# Request for expert review — claim #{claim_id}", "",
                      "## Question for the reviewer", "", question or "Is this claim, with the evidence below, defensible under the ASCI Code?", ""]
                     + block + ["", "---", DISCLAIMER])
