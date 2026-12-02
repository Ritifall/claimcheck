"""
ClaimCheck v2 — the claims register app.
Run:  streamlit run app.py

By default every visitor gets their own fresh copy of the demo register, so one person's
changes never show up for the next. Set CLAIMCHECK_DB=claimcheck.db to keep one shared,
persistent register instead (for example when using it for real).
"""
import json
import os
import tempfile

import pandas as pd
import streamlit as st

import register as R
from demo_rules import NEXT_RULES, NEXT_VERSION
from drift import check_copy, check_listing
from outputs import audit_pack, expert_case, influencer_kit
from precedents import PrecedentIndex, load

DB = os.environ.get("CLAIMCHECK_DB")  # None = a private demo register per visitor
REAL = "data/asci_real.csv"            # real ASCI decisions, each with a source link
SYNTH = "data/dev_synthetic.csv"       # synthetic claims used only to test the pipeline
DATA = REAL if os.path.exists(REAL) else SYNTH
CATEGORIES = ["Oral care", "Personal care", "Hair care", "Skin care", "Home care", "Food", "Beverages", "Dairy", "Baby care"]
FOOD = {"Food", "Beverages", "Dairy"}
BADGE = {"high": "🔴 High", "medium": "🟠 Medium", "low": "🟢 Low"}
LEVEL = {"critical": "error", "warning": "warning", "info": "info", "ok": "success"}

st.set_page_config(page_title="ClaimCheck", layout="wide")


def new_demo_register():
    from seed_demo import seed
    fd, path = tempfile.mkstemp(prefix="claimcheck_", suffix=".db")
    os.close(fd)
    return seed(path)


@st.cache_resource
def shared_register(path):
    if not os.path.exists(path):
        from seed_demo import seed
        return seed(path)
    return R.connect(path)


if DB:
    con = shared_register(DB)
else:
    if "con" not in st.session_state:
        st.session_state.con = new_demo_register()
    con = st.session_state.con
index = PrecedentIndex(load(DATA))

with st.sidebar:
    st.title("ClaimCheck")
    st.caption("Your brand's claims register")
    page = st.radio("Go to", ["Alerts", "Claim library", "Screen new claims", "Drift check", "Listing check",
                              "Influencer kit", "Guideline re-scan", "Competitor watch", "Accuracy"])
    st.divider()
    role = st.selectbox("I am", ["brand", "legal"], format_func=lambda r: "Brand manager" if r == "brand" else "Legal / regulatory")
    me = st.text_input("Name", "Priya" if role == "brand" else "Rahul")
    st.caption("Demo roles, not real logins. Pre-screening aid, not legal advice or ASCI pre-clearance.")
    if not DB:
        st.caption("This is your own copy of a fictional demo brand. Changes you make are seen only by you.")
        if st.button("Reset demo data"):
            st.session_state.con = new_demo_register()
            st.rerun()


def md(text):
    """Escape markdown characters so a claim like 'No. 1 brand*' displays as written."""
    return str(text).replace("*", "\\*").replace("_", "\\_")


def show_results(results):
    for r in results:
        box = getattr(st, LEVEL[r["level"]])
        extra = f"\n\nApproved wording: “{md(r['approved_text'])}”" if r.get("approved_text") else ""
        extra += f"\n\nSafer wording: {r['safer_rewrite']}" if r.get("safer_rewrite") else ""
        box(f"**“{md(r['text'])}”** — {md(r['message'])}{extra}")


# ---------------- Alerts ----------------
if page == "Alerts":
    st.header("What needs attention")
    claims = R.list_claims(con)
    health = R.live_claim_health(con)
    a, b, c, d = st.columns(4)
    a.metric("Claims in library", len(claims))
    b.metric("Approved & live", sum(x["status"] == "approved" for x in claims))
    c.metric("Waiting for legal", sum(x["status"] == "in_review" for x in claims))
    d.metric("Live claims with current proof", f"{health:.0%}" if health is not None else "—")
    al = R.alerts(con, days=30)
    if not al:
        st.success("Nothing needs attention.")
    for x in al:
        getattr(st, LEVEL[x["level"]])(f"**{md(x['claim'])}** — {md(x['message'])}")

# ---------------- Library ----------------
elif page == "Claim library":
    st.header("Claim library")
    claims = R.list_claims(con)
    rows = []
    for c in claims:
        live = R.current_evidence(con, c["id"])
        rows.append({"id": c["id"], "Claim": c["text"], "Status": c["status"], "Risk": BADGE[c["risk"]],
                     "Used in": len(R.where_used(con, c["id"])),
                     "Proof": "current" if live else ("expired/missing" if c["risk"] != "low" else "not needed"),
                     "Rules": c["rules_version"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    if not claims:
        st.stop()
    pick = st.selectbox("Open a claim", claims, format_func=lambda c: f"#{c['id']} {c['text']}")
    c = R.get_claim(con, pick["id"])
    st.subheader(f"“{c['text']}”")
    st.markdown(f"**Status:** {c['status']} · **Risk:** {BADGE[c['risk']]} · **Rule set:** {c['rules_version']}")
    t1, t2, t3, t4, t5 = st.tabs(["Verdict", "Evidence", "Where used", "History", "Share"])
    with t1:
        st.markdown(f"**Why:** {c['rationale']}")
        st.markdown(f"**ASCI reference:** {c['asci_ref'] or '—'}")
        st.markdown(f"**Evidence needed:** {c['evidence_needed'] or '—'}")
        if c["safer_rewrite"]:
            st.code(c["safer_rewrite"], language=None)
        for p in index.search(c["text"], k=3):
            tag = " · synthetic test data" if p.get("synthetic") == "yes" else ""
            src = f" · [source]({p['source_url']})" if p.get("source_url") else ""
            when = f" · {p['decision_month']}" if p.get("decision_month") else ""
            st.markdown(f"- Similar ASCI decision: “{md(p['claim_text'])}” → **{p['asci_outcome'].replace('_', ' ')}**{when}{src}{tag}")
        st.divider()
        options = {"brand": ["in_review", "retired"], "legal": ["approved", "rejected", "in_review", "retired"]}[role]
        new = st.selectbox("Change status", options)
        note = st.text_input("Note (optional)")
        if st.button("Update status"):
            try:
                R.set_status(con, c["id"], new, me, role, note)
                st.success(f"Status set to {new}.")
                st.rerun()
            except R.ApprovalError as e:
                st.error(str(e))
    with t2:
        ev = R.evidence_for(con, c["id"])
        if ev:
            st.dataframe(pd.DataFrame(ev)[["title", "kind", "source", "valid_from", "valid_until", "added_by"]], hide_index=True)
        else:
            st.info("No evidence on file.")
        with st.form("ev"):
            title = st.text_input("Evidence title", placeholder="Market share report, Jan–Jun 2026")
            kind = st.selectbox("Type", ["market data", "survey", "lab study", "clinical study", "certificate", "other"])
            src = st.text_input("Source / agency")
            c1, c2 = st.columns(2)
            vf = c1.date_input("Valid from", value=None)
            vu = c2.date_input("Valid until (leave empty if no end date)", value=None)
            if st.form_submit_button("Attach evidence") and title:
                R.attach_evidence(con, c["id"], title, kind, src, vf.isoformat() if vf else "", vu.isoformat() if vu else "", actor=me)
                st.rerun()
    with t3:
        used = R.where_used(con, c["id"])
        st.dataframe(pd.DataFrame(used)[["name", "channel", "sku"]] if used else pd.DataFrame(), hide_index=True)
        assets = [dict(a) for a in con.execute("SELECT * FROM assets ORDER BY name")]
        with st.form("use"):
            existing = st.selectbox("Link to an existing asset", [None] + assets, format_func=lambda a: "—" if a is None else a["name"])
            new_name = st.text_input("…or add a new asset")
            ch = st.selectbox("Channel", R.CHANNELS)
            if st.form_submit_button("Link"):
                aid = existing["id"] if existing else (R.add_asset(con, new_name, ch)["id"] if new_name else None)
                if aid:
                    R.link_usage(con, c["id"], aid, actor=me)
                    st.rerun()
    with t4:
        st.dataframe(pd.DataFrame(R.history(con, c["id"]))[["at", "actor", "action", "detail"]], hide_index=True)
    with t5:
        st.download_button("Download audit pack (for ASCI / CCPA requests)", audit_pack(con, c["id"]),
                           f"audit_pack_claim_{c['id']}.md")
        q = st.text_area("Question for an expert reviewer", "Is this claim, with the evidence on file, defensible under the ASCI Code?")
        st.download_button("Download case file for expert review", expert_case(con, c["id"], q), f"expert_case_claim_{c['id']}.md")
        st.caption("Send the case file to ASCI's Advertising Advice service or an independent expert reviewer.")

# ---------------- Screen ----------------
elif page == "Screen new claims":
    st.header("Screen new claims")
    cat = st.selectbox("Category", CATEGORIES)
    txt = st.text_area("One claim per line", height=150, placeholder="Kills 99.9% germs\nNow with natural mint")
    if st.button("Screen and add to library", type="primary") and txt.strip():
        for line in [l for l in txt.splitlines() if l.strip()]:
            c, created = R.add_claim(con, line, category=cat, is_food=cat in FOOD, owner=me, index=index)
            msg = "added as draft" if created else f"already in library (status: {c['status']}) — reuse it"
            getattr(st, "warning" if c["risk"] != "low" else "success")(f"{BADGE[c['risk']]} · **{c['text']}** — {msg}")

# ---------------- Drift ----------------
elif page == "Drift check":
    st.header("Drift check")
    st.write("Paste new ad copy, a script or a creator caption. ClaimCheck compares it with your approved claims.")
    cat = st.selectbox("Category", CATEGORIES)
    copy = st.text_area("Copy", height=180, placeholder="India's No. 1 toothpaste brand\nRecommended by all dentists\n90% fresher breath")
    if st.button("Check copy", type="primary") and copy.strip():
        show_results(check_copy(con, copy, category=cat, is_food=cat in FOOD))

# ---------------- Listing ----------------
elif page == "Listing check":
    st.header("E-commerce listing check")
    st.write("Paste a marketplace listing. Sellers and agencies often edit these without legal review.")
    cat = st.selectbox("Category", CATEGORIES)
    title = st.text_input("Listing title")
    bullets = st.text_area("Bullet points (one per line)", height=140)
    desc = st.text_area("Description (optional)", height=80)
    if st.button("Check listing", type="primary") and (title or bullets):
        show_results(check_listing(con, title, bullets.splitlines(), desc, category=cat, is_food=cat in FOOD))

# ---------------- Influencer kit ----------------
elif page == "Influencer kit":
    st.header("Influencer brief kit")
    st.write("Creators get only approved claims, word for word, plus what never to say.")
    brand = st.text_input("Brand", "Brightora")
    product = st.text_input("Product", "Toothpaste")
    camp = st.text_input("Campaign", "")
    kit = influencer_kit(con, brand, product, camp)
    st.download_button("Download creator brief", kit, "creator_brief.md")
    st.markdown(kit)

# ---------------- Re-scan ----------------
elif page == "Guideline re-scan":
    st.header("Guideline re-scan")
    st.write("When ASCI or FSSAI issue a new guideline, re-check every live claim against the updated rules.")
    st.info(f"Demo: rule set {NEXT_VERSION} adds an example 'safety absolute' rule. It is NOT a real ASCI guideline.")
    changed = R.rescan(con, NEXT_RULES, NEXT_VERSION, apply=False)
    if not changed:
        st.success("No live claim is affected.")
    else:
        st.dataframe(pd.DataFrame(changed)[["claim", "status", "was", "now", "new_rules", "assets"]], hide_index=True)
        if role == "legal" and st.button("Apply and send affected approved claims back to review"):
            R.rescan(con, NEXT_RULES, NEXT_VERSION, apply=True, actor=me)
            st.success("Done. Affected approved claims are back in legal review.")
        elif role != "legal":
            st.caption("Legal applies a re-scan.")

# ---------------- Competitor ----------------
elif page == "Competitor watch":
    st.header("Competitor claim watch")
    st.write("Log claims rival brands make. ClaimCheck screens them so you can avoid the same mistakes, "
             "or consider an ASCI complaint after your legal team reviews.")
    with st.form("comp"):
        b = st.text_input("Brand")
        t = st.text_input("Claim seen")
        w = st.selectbox("Where", ["TV", "Pack", "Digital", "Influencer", "E-commerce", "Print"])
        d = st.date_input("Seen on")
        cat = st.selectbox("Category", CATEGORIES)
        if st.form_submit_button("Add") and b and t:
            R.add_competitor_claim(con, b, t, w, d.isoformat(), cat, cat in FOOD)
            st.rerun()
    rows = R.competitor_claims(con)
    if rows:
        df = pd.DataFrame(rows)
        df["risk"] = df["risk"].map(BADGE)
        df["rules"] = df["rule_ids"].map(lambda s: ", ".join(json.loads(s)) or "—")
        st.dataframe(df[["brand", "text", "seen_where", "seen_on", "risk", "rules"]], hide_index=True, use_container_width=True)

# ---------------- Accuracy ----------------
elif page == "Accuracy":
    st.header("How often does ClaimCheck catch what ASCI acted on?")
    if not os.path.exists(REAL):
        st.warning("No real ASCI data found (data/asci_real.csv).")
        st.stop()
    from real_eval import score, split
    rows = load(REAL)
    test = score([r for r in rows if split(r) == "test"])
    allr = score(rows)
    st.write(f"Tested on {len(rows)} real FMCG claims from ASCI's published decisions (2014–2024). "
             "The rules were improved using only decisions up to 2018; the score below is on decisions from 2019 on, "
             "which the rules never saw.")
    a, b, c = st.columns(3)
    a.metric("Risky claims caught (2019+, unseen)", f"{test['recall']:.0%}", help="Target 85%")
    b.metric("Caught", f"{test['caught']} of {test['risky_claims']}")
    c.metric("Before the rule update (same set)", "30%")
    st.info("Precision (how many flags were justified) is not measured yet: ASCI publishes few cleared claims. "
            f"Of the {allr['cleared_claims']} cleared claims found, ClaimCheck flagged {allr['false_alarms_on_cleared']} — "
            "it leans towards flagging, by design, so legal reviews more rather than misses more.")
    st.subheader("Caught, by category (all decisions)")
    st.dataframe(pd.DataFrame([{"Category": k, "Caught": v} for k, v in allr["recall_by_category"].items()]),
                 hide_index=True)
    st.subheader("What it still misses (2019+)")
    st.dataframe(pd.DataFrame({"Claim ASCI acted on": test["missed"]}), hide_index=True, use_container_width=True)
    st.caption("Sources: ASCI monthly CCC reports and complaint outcomes, plus news coverage of ASCI decisions; "
               "every row in data/asci_real.csv carries its source link.")
