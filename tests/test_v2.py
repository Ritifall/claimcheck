"""Tests for the v2 features. Run: python -m pytest -q"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import register as R  # noqa: E402
from demo_rules import NEXT_RULES, NEXT_VERSION  # noqa: E402
from drift import check_copy, check_listing, escalations  # noqa: E402
from outputs import audit_pack, expert_case, influencer_kit  # noqa: E402
from seed_demo import seed  # noqa: E402


@pytest.fixture
def con(tmp_path):
    c = seed(str(tmp_path / "t.db"))
    yield c
    c.close()


def find(con, text):
    return next(c for c in R.list_claims(con) if c["text"] == text)


def test_same_claim_is_stored_once(con):
    c, created = R.add_claim(con, "india's no. 1 toothpaste brand*!")
    assert not created and c["text"] == "India's No. 1 toothpaste brand*"


def test_only_legal_can_approve(con):
    c = find(con, "Made with natural clove oil")
    with pytest.raises(R.ApprovalError):
        R.set_status(con, c["id"], "approved", "Priya", "brand")
    R.set_status(con, c["id"], "approved", "Rahul", "legal")
    assert R.get_claim(con, c["id"])["status"] == "approved"


def test_high_risk_needs_current_evidence_to_approve(con):
    c, _ = R.add_claim(con, "Clinically proven to whiten in 7 days")
    with pytest.raises(R.ApprovalError):
        R.set_status(con, c["id"], "approved", "Rahul", "legal")
    R.attach_evidence(con, c["id"], "Whitening study", "lab study", valid_until="2099-01-01")
    R.set_status(con, c["id"], "approved", "Rahul", "legal")


def test_alerts_flag_expired_and_expiring_evidence(con):
    al = R.alerts(con, days=30)
    msgs = {(a["claim"], a["level"]) for a in al}
    assert ("Recommended by 8 out of 10 dentists surveyed*", "critical") in msgs
    assert ("India's No. 1 toothpaste brand*", "warning") in msgs


def test_where_used_and_history(con):
    c = find(con, "India's No. 1 toothpaste brand*")
    assert len(R.where_used(con, c["id"])) == 3
    actions = [h["action"] for h in R.history(con, c["id"])]
    assert actions[0] == "screened" and "status: in_review -> approved" in actions


def test_escalation_detects_dropped_qualifier_and_absolute():
    esc = escalations("Up to 90% fresher breath in lab tests*", "100% fresher breath")
    assert any("up to" in e for e in esc) and any("100%" in e for e in esc)


def test_drift_check_classifies_copy(con):
    copy = ("India's No. 1 toothpaste brand*\n"
            "Recommended by all dentists\n"
            "Permanent solution for sensitivity\n"
            "Kills 99.9% germs\n"
            "Brightora comes in a new mint flavour")
    res = {r["text"]: r["status"] for r in check_copy(con, copy)}
    assert res["India's No. 1 toothpaste brand*"] == "approved"
    assert res["Recommended by all dentists"] == "drifted"
    assert res["Permanent solution for sensitivity"] == "rejected-claim"
    assert res["Kills 99.9% germs"] == "new-claim"
    assert res["Brightora comes in a new mint flavour"] == "no-claim"


def test_listing_check_uses_same_engine(con):
    res = check_listing(con, "Brightora Toothpaste 100 g - India's No. 1 brand", ["90% fresher breath", "Cures sensitivity permanently"])
    assert {r["status"] for r in res} & {"drifted", "new-claim"}


def test_guideline_rescan_reopens_affected_claims(con):
    changed = R.rescan(con, NEXT_RULES, NEXT_VERSION, apply=True)
    texts = [c["claim"] for c in changed]
    assert "Gentle enough for the whole family" in texts
    c = find(con, "Gentle enough for the whole family")
    assert c["status"] == "in_review" and c["rules_version"] == NEXT_VERSION


def test_outputs_generate(con):
    kit = influencer_kit(con, "Brightora", "Toothpaste")
    assert "word for word" in kit and "Permanent solution for sensitivity" in kit
    c = find(con, "India's No. 1 toothpaste brand*")
    pack = audit_pack(con, c["id"])
    assert "Market share report" in pack and "Brightora Amazon listing" in pack
    assert "Request for expert review" in expert_case(con, c["id"], "")


def test_live_claim_health(con):
    h = R.live_claim_health(con)
    assert 0 < h < 1   # the dentist claim's evidence has expired


def test_competitor_watch(con):
    risky = [c for c in R.competitor_claims(con) if c["risk"] != "low"]
    assert any("forever" in c["text"] for c in risky)


def test_real_asci_recall_does_not_regress():
    """Guard the measured result: on real ASCI decisions from 2019 on (never used to tune rules),
    ClaimCheck caught 41 of 50. A rule change that lowers this should fail loudly."""
    from precedents import load
    from real_eval import score, split
    root = os.path.dirname(os.path.dirname(__file__))
    rows = load(os.path.join(root, "data", "asci_real.csv"))
    test = score([r for r in rows if split(r) == "test"])
    assert test["risky_claims"] == 50
    assert test["recall"] >= 0.82
