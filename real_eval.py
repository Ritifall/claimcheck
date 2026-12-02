"""
Score ClaimCheck on REAL ASCI decisions (data/asci_real.csv).

Time split, so the score is honest:
  dev  = decisions up to 2018 (or undated)  -> may be used to improve the rules
  test = decisions from 2019 onwards        -> never looked at while changing rules

Usage: python real_eval.py            (rules only)
       python real_eval.py --llm      (rules + Claude, needs ANTHROPIC_API_KEY)
"""
import argparse, json
from collections import Counter, defaultdict
from checker import review, is_flagged
from precedents import load


def split(row):
    m = row["decision_month"]
    return "test" if m and m >= "2019" else "dev"


def score(rows, use_llm=False):
    c, by_cat, misses, false_alarms = Counter(), defaultdict(Counter), [], []
    for r in rows:
        res = review(r["claim_text"], category=r["category"], is_food=r["is_food"] == "yes", use_llm=use_llm)
        pred, gold = is_flagged(res), r["label_risky"] == "1"
        if gold:
            c["risky"] += 1; by_cat[r["category"]]["risky"] += 1
            if pred:
                c["caught"] += 1; by_cat[r["category"]]["caught"] += 1
            else:
                misses.append(r["claim_text"])
        else:
            c["cleared"] += 1
            if pred:
                false_alarms.append(r["claim_text"])
    recall = c["caught"] / c["risky"] if c["risky"] else None
    return {"n": len(rows), "risky_claims": c["risky"], "caught": c["caught"],
            "recall": round(recall, 3) if recall is not None else None,
            "cleared_claims": c["cleared"], "false_alarms_on_cleared": len(false_alarms),
            "recall_by_category": {k: f"{v['caught']}/{v['risky']}" for k, v in sorted(by_cat.items())},
            "missed": misses, "false_alarms": false_alarms}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--llm", action="store_true"); a = ap.parse_args()
    rows = load("data/asci_real.csv")
    for name in ("dev", "test", "all"):
        part = rows if name == "all" else [r for r in rows if split(r) == name]
        rep = score(part, a.llm)
        print(f"\n== {name.upper()} ({rep['n']} claims) ==")
        print(json.dumps({k: v for k, v in rep.items() if k not in ("missed",)}, indent=1, ensure_ascii=False))
        if name != "all":
            print("missed:", *rep["missed"], sep="\n  - ")
