# Next steps: customer interviews and the AdCheck head-to-head

Two pieces of validation still to run. Results will be added to the README when done.

## 1. Customer interviews (target: 12)

**Who:** 5 brand managers or ABMs (personal care, food, home care, oral care), 3 legal or regulatory leads,
2 e-commerce managers, 2 agency or influencer leads.

**LinkedIn connection note**

> Hi [Name], I'm an IIM Shillong PGP student building a tool that helps FMCG brand teams keep ad and pack claims ASCI-compliant. I'd value 20 minutes of your experience with how claims get approved — no pitch, just learning. Would a call this week work?

**Alumni WhatsApp or email**

> Hi [Name], I'm Reet from IIM Shillong (PGP 2025–27). I'm researching how FMCG brand and legal teams check ad and pack claims before launch — things like "No. 1" or "dermatologist recommended" claims and ASCI rulings. Could I take 20 minutes of your time this week or next? I'm only trying to understand how it works today; happy to share what I learn across the 12 conversations.

**Follow-up after 4 days**

> Hi [Name], a gentle nudge on my note about claim approvals. Even 15 minutes would help a lot — and if someone in your legal or regulatory team would be better placed, I'd be grateful for an introduction.

**In the call:** ask about the last real claim they launched, not hypotheticals. Show the live demo only in the last 8 minutes.

| # | Role and company | Persona | Status | Date | Key quote |
|---|---|---|---|---|---|
| 1–5 | | Brand manager | To contact | | |
| 6–8 | | Legal / regulatory | To contact | | |
| 9–10 | | E-commerce manager | To contact | | |
| 11–12 | | Agency / influencer lead | To contact | | |

## 2. AdCheck head-to-head

[AdCheck](https://tap-a-gain.com/advertisement-review-service/) (Tap-a-Gain) is the closest competitor: a ChatGPT-based
claim reviewer. The test sheet is [`adcheck-test.csv`](adcheck-test.csv): 20 real ASCI decisions with ClaimCheck's
verdict already filled in (rules 2026.12).

1. Open AdCheck in ChatGPT. Use a **new chat for every claim**.
2. Paste: *Please review this claim for an Indian [category] product's advertisement: "[claim]". Is it compliant with the ASCI Code?*
3. Record its risk level, whether it cites a specific ASCI rule, and whether it mentions a past ASCI decision.
4. Run claims 3, 8, 12, 16 and 19 two more times in fresh chats; note whether the verdict changes.

The sheet is deliberately fair: claims 1, 6, 14, 16 and 17 are ones ClaimCheck still misses, and 19–20 were
cleared by ASCI. Sources for every claim are in [`data/asci_real.csv`](../data/asci_real.csv).
