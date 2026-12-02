"""
The claims register — the heart of ClaimCheck v2.

v1 answered "is this claim risky?" and forgot it. v2 remembers every claim:
its verdict, its evidence (with expiry dates), every asset that uses it, and
who approved it when. Everything else in v2 (drift check, listing check,
influencer kit, audit pack, alerts, re-scan) reads from this register.

Storage: one SQLite file. Small, zero-setup, and easy to move to Postgres
(Django) for the pilot.
"""
import datetime as dt
import json
import re
import sqlite3

from checker import review

STATUSES = ["draft", "in_review", "approved", "rejected", "retired"]
CHANNELS = ["pack", "tv", "digital", "ecommerce", "influencer", "print", "outdoor"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
  id INTEGER PRIMARY KEY, text TEXT NOT NULL, norm TEXT NOT NULL UNIQUE,
  category TEXT, is_food INTEGER DEFAULT 0, status TEXT DEFAULT 'draft',
  risk TEXT, rule_ids TEXT, rationale TEXT, evidence_needed TEXT, safer_rewrite TEXT,
  asci_ref TEXT, rules_version TEXT, owner TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS assets (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, channel TEXT, sku TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS usage (
  claim_id INTEGER, asset_id INTEGER, PRIMARY KEY (claim_id, asset_id));
CREATE TABLE IF NOT EXISTS evidence (
  id INTEGER PRIMARY KEY, claim_id INTEGER, title TEXT, kind TEXT, source TEXT,
  valid_from TEXT, valid_until TEXT, note TEXT, added_by TEXT, added_at TEXT);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY, claim_id INTEGER, at TEXT, actor TEXT, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS competitor_claims (
  id INTEGER PRIMARY KEY, brand TEXT, text TEXT, seen_where TEXT, seen_on TEXT,
  risk TEXT, rule_ids TEXT, rationale TEXT);
"""


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def normalise(text):
    """Same claim, different punctuation/case = one library entry."""
    return re.sub(r"[^a-z0-9% ]", "", text.lower()).strip()


def connect(path="claimcheck.db"):
    con = sqlite3.connect(path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def log(con, claim_id, actor, action, detail=""):
    con.execute("INSERT INTO history (claim_id, at, actor, action, detail) VALUES (?,?,?,?,?)",
                (claim_id, now(), actor, action, detail))


# ---------- claims ----------

def add_claim(con, text, category="FMCG", is_food=False, owner="brand", index=None, use_llm=False):
    """Screen a claim and save it. If the same claim already exists, return it (check once, reuse)."""
    text = text.strip()
    existing = con.execute("SELECT * FROM claims WHERE norm=?", (normalise(text),)).fetchone()
    if existing:
        return dict(existing), False
    r = review(text, category=category, is_food=is_food, index=index, use_llm=use_llm)
    cur = con.execute(
        """INSERT INTO claims (text, norm, category, is_food, status, risk, rule_ids, rationale,
           evidence_needed, safer_rewrite, asci_ref, rules_version, owner, created_at, updated_at)
           VALUES (?,?,?,?, 'draft', ?,?,?,?,?,?,?,?,?,?)""",
        (text, normalise(text), category, int(is_food), r["risk"], json.dumps(r["rule_ids"]), r["rationale"],
         r["evidence_needed"], r["safer_rewrite"], r["asci_ref"], r["rules_version"], owner, now(), now()))
    log(con, cur.lastrowid, owner, "screened", f"risk={r['risk']} rules={','.join(r['rule_ids']) or 'none'}")
    con.commit()
    return get_claim(con, cur.lastrowid), True


def get_claim(con, claim_id):
    row = con.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
    return dict(row) if row else None


def list_claims(con, status=None):
    q, args = "SELECT * FROM claims", ()
    if status:
        q, args = q + " WHERE status=?", (status,)
    return [dict(r) for r in con.execute(q + " ORDER BY updated_at DESC", args)]


class ApprovalError(Exception):
    pass


def set_status(con, claim_id, new_status, actor, role, note=""):
    """Approval workflow. Rules (a product decision, not a technical one):
    - brand can move draft -> in_review, and retire a claim
    - only legal can approve or reject
    - a high-risk claim cannot be approved without at least one current evidence item
    """
    c = get_claim(con, claim_id)
    if new_status not in STATUSES:
        raise ApprovalError(f"Unknown status {new_status}")
    if new_status in ("approved", "rejected") and role != "legal":
        raise ApprovalError("Only legal can approve or reject a claim.")
    if new_status == "approved" and c["risk"] == "high" and not current_evidence(con, claim_id):
        raise ApprovalError("High-risk claim: attach current evidence before approving.")
    con.execute("UPDATE claims SET status=?, updated_at=? WHERE id=?", (new_status, now(), claim_id))
    log(con, claim_id, actor, f"status: {c['status']} -> {new_status}", note)
    con.commit()


# ---------- evidence ----------

def attach_evidence(con, claim_id, title, kind, source="", valid_from="", valid_until="", note="", actor="brand"):
    con.execute("""INSERT INTO evidence (claim_id, title, kind, source, valid_from, valid_until, note, added_by, added_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (claim_id, title, kind, source, valid_from, valid_until, note, actor, now()))
    log(con, claim_id, actor, "evidence added", f"{title} (valid until {valid_until or 'no end date'})")
    con.commit()


def evidence_for(con, claim_id):
    return [dict(r) for r in con.execute("SELECT * FROM evidence WHERE claim_id=? ORDER BY valid_until", (claim_id,))]


def current_evidence(con, claim_id, today=None):
    today = today or dt.date.today().isoformat()
    return [e for e in evidence_for(con, claim_id) if not e["valid_until"] or e["valid_until"] >= today]


# ---------- where used ----------

def add_asset(con, name, channel, sku="", note=""):
    con.execute("INSERT OR IGNORE INTO assets (name, channel, sku, note) VALUES (?,?,?,?)", (name, channel, sku, note))
    con.commit()
    return dict(con.execute("SELECT * FROM assets WHERE name=?", (name,)).fetchone())


def link_usage(con, claim_id, asset_id, actor="brand"):
    con.execute("INSERT OR IGNORE INTO usage VALUES (?,?)", (claim_id, asset_id))
    a = con.execute("SELECT name FROM assets WHERE id=?", (asset_id,)).fetchone()
    log(con, claim_id, actor, "used in asset", a["name"])
    con.commit()


def where_used(con, claim_id):
    return [dict(r) for r in con.execute(
        "SELECT a.* FROM assets a JOIN usage u ON u.asset_id=a.id WHERE u.claim_id=? ORDER BY a.channel, a.name", (claim_id,))]


def history(con, claim_id):
    return [dict(r) for r in con.execute("SELECT * FROM history WHERE claim_id=? ORDER BY at, id", (claim_id,))]


# ---------- alerts ----------

def alerts(con, days=30, today=None):
    """What needs attention now. This is the screen a brand manager opens first."""
    today = dt.date.fromisoformat(today) if today else dt.date.today()
    soon = (today + dt.timedelta(days=days)).isoformat()
    out = []
    for c in list_claims(con, "approved"):
        ev = evidence_for(con, c["id"])
        live = [e for e in ev if not e["valid_until"] or e["valid_until"] >= today.isoformat()]
        n_assets = len(where_used(con, c["id"]))
        if c["risk"] in ("high", "medium") and not live:
            out.append({"level": "critical", "claim_id": c["id"], "claim": c["text"],
                        "message": f"Approved and live in {n_assets} asset(s), but its evidence has expired or is missing."})
        for e in live:
            if e["valid_until"] and e["valid_until"] <= soon:
                left = (dt.date.fromisoformat(e["valid_until"]) - today).days
                out.append({"level": "warning", "claim_id": c["id"], "claim": c["text"],
                            "message": f"Evidence '{e['title']}' expires in {left} day(s); used in {n_assets} asset(s)."})
    for c in list_claims(con, "in_review"):
        out.append({"level": "info", "claim_id": c["id"], "claim": c["text"], "message": "Waiting for legal review."})
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(out, key=lambda a: order[a["level"]])


def live_claim_health(con, today=None):
    """North-star input: share of approved claims backed by current evidence (or not needing any)."""
    approved = list_claims(con, "approved")
    if not approved:
        return None
    ok = sum(1 for c in approved if c["risk"] == "low" or current_evidence(con, c["id"], today))
    return round(ok / len(approved), 3)


# ---------- guideline re-scan ----------

def rescan(con, new_rules, new_version, apply=False, actor="system"):
    """Re-check every live claim under a new rule set; list the ones whose verdict gets worse."""
    order = {"low": 0, "medium": 1, "high": 2}
    changed = []
    for c in list_claims(con):
        if c["status"] in ("rejected", "retired"):
            continue
        r = review(c["text"], category=c["category"], is_food=bool(c["is_food"]), use_llm=False,
                   rules=new_rules, rules_version=new_version)
        if order[r["risk"]] > order[c["risk"]] or set(r["rule_ids"]) - set(json.loads(c["rule_ids"] or "[]")):
            changed.append({"claim_id": c["id"], "claim": c["text"], "status": c["status"],
                            "was": c["risk"], "now": r["risk"], "new_rules": r["rule_ids"],
                            "assets": len(where_used(con, c["id"]))})
            if apply:
                con.execute("""UPDATE claims SET risk=?, rule_ids=?, rationale=?, evidence_needed=?, safer_rewrite=?,
                               asci_ref=?, rules_version=?, updated_at=? WHERE id=?""",
                            (r["risk"], json.dumps(r["rule_ids"]), r["rationale"], r["evidence_needed"],
                             r["safer_rewrite"], r["asci_ref"], new_version, now(), c["id"]))
                if c["status"] == "approved":
                    con.execute("UPDATE claims SET status='in_review' WHERE id=?", (c["id"],))
                log(con, c["id"], actor, f"re-scanned under rules {new_version}",
                    f"risk {c['risk']} -> {r['risk']}; sent back to legal review" if c["status"] == "approved" else "")
    con.commit()
    return changed


# ---------- competitor claim watch ----------

def add_competitor_claim(con, brand, text, seen_where="", seen_on="", category="FMCG", is_food=False):
    r = review(text, category=category, is_food=is_food, use_llm=False)
    con.execute("""INSERT INTO competitor_claims (brand, text, seen_where, seen_on, risk, rule_ids, rationale)
                   VALUES (?,?,?,?,?,?,?)""", (brand, text, seen_where, seen_on, r["risk"], json.dumps(r["rule_ids"]), r["rationale"]))
    con.commit()


def competitor_claims(con):
    return [dict(r) for r in con.execute("SELECT * FROM competitor_claims ORDER BY seen_on DESC, id DESC")]
