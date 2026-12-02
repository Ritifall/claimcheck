"""
Measure how often ClaimCheck agrees with actual ASCI decisions.

Usage:
  python eval.py data/dev_synthetic.csv            # rules only (no API key needed)
  python eval.py data/asci_labelled.csv --llm      # rules + Claude, grounded in precedents

Each claim is checked against precedents from every OTHER row (leave-one-out), so the
tool never sees the answer it is being graded on.
"""
import argparse, csv, json
from collections import Counter, defaultdict
from checker import review, is_flagged
from precedents import PrecedentIndex, load


def kappa(tp, fp, fn, tn):
    n = tp + fp + fn + tn
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def run(path, use_llm=False):
    rows = load(path)
    c = Counter()
    by_cat = defaultdict(Counter)
    misses = []
    for i, r in enumerate(rows):
        others = PrecedentIndex(rows[:i] + rows[i + 1:])
        res = review(r["claim_text"], category=r["category"], is_food=r["is_food"] == "yes",
                     index=others, use_llm=use_llm)
        pred, gold = is_flagged(res), r["label_risky"] == "1"
        key = {(True, True): "tp", (True, False): "fp", (False, True): "fn", (False, False): "tn"}[(pred, gold)]
        c[key] += 1
        by_cat[r["category"]][key] += 1
        if key in ("fp", "fn"):
            misses.append({"type": "false alarm" if key == "fp" else "missed", "claim": r["claim_text"],
                           "asci": r["asci_outcome"], "tool": res["risk"], "rules": res["rule_ids"]})

    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
    n = tp + fp + fn + tn
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    report = {
        "dataset": path, "mode": "rules+llm" if use_llm else "rules", "n": n,
        "agreement_with_asci": round((tp + tn) / n, 3),
        "recall_risky": round(recall, 3),          # North-star guardrail: missed risky claims are costly
        "precision_risky": round(precision, 3),    # too many false alarms -> brand teams stop trusting it
        "f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0,
        "cohens_kappa": round(kappa(tp, fp, fn, tn), 3),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "recall_by_category": {k: round(v["tp"] / (v["tp"] + v["fn"]), 2) for k, v in by_cat.items() if v["tp"] + v["fn"]},
        "disagreements": misses,
    }
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--llm", action="store_true")
    a = ap.parse_args()
    rep = run(a.path, a.llm)
    print(json.dumps({k: v for k, v in rep.items() if k != "disagreements"}, indent=2))
    print("\nDisagreements with ASCI:")
    for m in rep["disagreements"]:
        print(f"  [{m['type']}] {m['claim']!r} — ASCI: {m['asci']}, tool: {m['tool']} {m['rules']}")
