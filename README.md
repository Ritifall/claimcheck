# ClaimCheck — a claims register for ASCI-compliant advertising

**Live demo:** [claimcheck-reet.streamlit.app](https://claimcheck-reet.streamlit.app/) · **Case study:** [PM case study](https://claude.ai/artifact/CwFtU1DF3G2yKGtxHBNKkS) · Backup demo (runs in your browser): [ritifall.github.io/claimcheck](https://ritifall.github.io/claimcheck/)

ClaimCheck helps FMCG brand and legal teams keep their ad and pack claims compliant with the
ASCI Code (Advertising Standards Council of India). It screens each claim against claim-type rules
and similar past ASCI decisions, then keeps track of the claim after approval: where it is used,
whether its evidence is still valid, and whether anyone has reworded it.

> Portfolio project. A pre-screening aid, not legal advice or ASCI pre-clearance.
> The demo brand ("Brightora" toothpaste) and all its claims and reports are fictional.

[![Watch the 96-second ClaimCheck demo](docs/video-poster.png)](https://ritifall.github.io/claimcheck/docs/claimcheck-demo.mp4)

**▶ [Watch the 96-second walkthrough](https://ritifall.github.io/claimcheck/docs/claimcheck-demo.mp4)** · **Validation in progress:** [customer interviews and AdCheck head-to-head](docs/next-steps.md)

![Alerts page](docs/alerts.png)

## The problem

- ASCI reviewed 11,581 cases in FY 2025-26, and 98% of the ads it scrutinised needed changes. Personal care and food & beverages were among the most violative sectors.
- Brands reuse the same 20–40 claims across many packs, TV ads, e-commerce listings and creator posts.
- Once a claim is approved, nobody tracks it. Proof goes out of date, and agencies, sellers and creators reword it ("up to 90%" becomes "90%").

## Why it's built this way

The first version was a claim screener. Competitor research found **AdCheck by Tap-a-Gain**, a free AI
screener led by a former ASCI Secretary-General, which already checks single ads well. Rather than
copy it, ClaimCheck moved to what a one-ad screener doesn't do: **remember every claim and keep
checking it after approval.**

## Features

| Feature | What it does |
|---|---|
| Claim screening | Risk level, the ASCI rule involved, evidence needed, safer wording, similar past ASCI decisions |
| Claim library + where-used | Each claim stored once and linked to every pack, ad and listing that uses it |
| Evidence vault + expiry alerts | Proof attached with a valid-until date; alert before it lapses |
| Approvals with history | Only legal can approve; a high-risk claim needs current evidence; every change logged |
| Drift check | Compares new copy with approved claims and names what changed |
| E-commerce listing check | Same engine, for Amazon or Flipkart listings |
| Influencer brief kit | Approved claims for creators to use word for word, plus what never to say |
| Audit pack | One file with the claim, evidence, where it's used and its approval history |
| Guideline re-scan | Re-checks live claims when rules change; affected approvals go back to legal |
| Competitor claim watch | Screens rivals' claims |
| Accuracy page | Agreement with ASCI decisions: recall, precision, Cohen's kappa |

![Drift check](docs/drift-check.png)

## AI/ML and tools

- **NLP rule engine:** pattern-based classification of 15 claim types ASCI often acts on
- **Retrieval:** TF-IDF similarity search for the most similar past ASCI decisions
- **LLM layer:** Claude API (Anthropic) reviews claims using the retrieved precedents; falls back to rules if unavailable
- **Text similarity:** drift detection between new copy and approved claims
- **Evaluation:** recall on 106 real ASCI decisions with a time-based split (tune on pre-2019, test on 2019+)
- **Stack:** Python, pandas, SQLite, Streamlit, pytest (23 tests)

## How it's measured

- **North star:** claim health — the share of a brand's live claims that are approved, backed by current proof, and worded as approved.
- **Model guardrails:** recall ≥ 0.85 and precision ≥ 0.70 on real ASCI decisions.

### Results on real ASCI decisions

I built a test set of **106 real FMCG claims from ASCI's published decisions (2014–2024)**, each with
its source link (`data/asci_real.csv`). To keep the score honest, rules were improved using only the
decisions up to 2018; the score is reported on the decisions from 2019 on, which the rules never saw.

| Version | Risky claims caught, 2019+ decisions (recall) |
|---|---|
| Rules v2026.11 (written before seeing real data) | 30% (15 of 50) |
| Rules v2026.12 (improved on pre-2019 decisions only) | **82% (41 of 50)** |

**What this taught me:** on 30 synthetic claims I had written myself, the first rules scored 88%. On real
decisions they scored 21%. Synthetic data had overstated performance about fourfold, because I wrote it
in the same style as the rules.

**Limits, stated plainly:**
- Precision isn't measured yet. ASCI publishes few cleared claims; of the 2 found, both were flagged.
  The rules lean towards flagging by design (a missed claim costs more than a legal review).
- Still missed: denigration in Hindi/Hinglish, duration claims ("burns for 3 hours"), award claims.
- Customer interviews are the next step.

## Run it locally

```
pip install -r requirements.txt
streamlit run app.py        # each visitor gets their own copy of the demo data
python -m pytest -q         # run the tests
```

Optional: set `ANTHROPIC_API_KEY` to turn on the Claude review layer.

## Code map

| File | Role |
|---|---|
| `rules.py` | The 15 claim-type rules, versioned |
| `checker.py` | Turns a claim into a verdict (rules, then optional LLM) |
| `precedents.py` | TF-IDF search over past ASCI decisions |
| `register.py` | The claims register: library, evidence, approvals, alerts, re-scan |
| `drift.py` | Drift and listing checks |
| `outputs.py` | Creator brief, audit pack, expert case file |
| `real_eval.py` | Recall on real ASCI decisions, dev/test split |
| `eval.py` | Accuracy on the synthetic pipeline-test set |
| `app.py` | The Streamlit app |

Sources for the figures above: ASCI Annual Complaints Report 2025-26; tap-a-gain.com. Full list in the case study.

Built by Ritika Chawla (IIM Shillong, PGP 2025–27).
