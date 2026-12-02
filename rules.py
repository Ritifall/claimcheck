"""
ClaimCheck rule library: claim *types* that ASCI and related regulators repeatedly act on.

Each rule = how to spot the claim type, which code it touches, what evidence would
substantiate it, and how to reword it. This is the deterministic first pass; the LLM
layer (checker.py) refines it using precedents from the labelled ASCI dataset.

IMPORTANT: clause references are at chapter/guideline level and must be checked against
the current ASCI Code Book (ascionline.in) before anyone relies on them.
"""
import re

RULESET_VERSION = "2026.12"

RULES = [
    {
        "id": "leadership",
        "name": "Leadership / 'No. 1' claim",
        "patterns": [r"\b(no\.?|number|#)\s?1\b", r"\bindia'?s (largest|biggest|leading|favourite|favorite|most trusted)\b",
                     r"\b(market leader|leading brand|top[- ]selling|best[- ]selling)\b"],
        "risk": "high",
        "asci": "Chapter I.1 (substantiation), I.2 (source & date of research); Guidelines on Awards/Rankings",
        "other": "CCPA Misleading Ads Guidelines 2022",
        "why": "A leadership claim compares you with every competitor. ASCI regularly upholds complaints where "
               "the market-share basis, period and source are not shown.",
        "evidence": "Independent market-share data (e.g. Nielsen/Kantar) for a stated category, geography and period; "
                    "source and date shown in the ad.",
        "rewrite": "India's No. 1 {category} brand* — *Source: [agency], [category], [geography], [period].",
    },
    {
        "id": "expert-endorsement",
        "name": "Professional endorsement ('doctor / dentist recommended')",
        "patterns": [r"\b(doctor|dentist|dermatologist|paediatrician|pediatrician|gynaecologist|expert|scientist)s?[- ](recommended|approved|tested|trusted)\b",
                     r"\brecommended by (doctors|dentists|dermatologists|experts)\b", r"\b\d+ (out of|in) \d+ (doctors|dentists|dermatologists|paediatricians|pediatricians|experts)\b"],
        "risk": "high",
        "asci": "Chapter I.1, I.2 (independent research: source and date)",
        "other": "CCPA Guidelines 2022 (endorsements); professional-body rules where a named doctor appears",
        "why": "Implies independent professional judgement. Needs a properly designed survey of practising "
               "professionals, not a sponsored panel.",
        "evidence": "Independent survey of practising professionals: sample size, method, question wording, date, agency.",
        "rewrite": "Recommended by {n} out of {N} dentists surveyed* — *[agency] survey of {N} practising dentists, [month year].",
    },
    {
        "id": "absolute-natural",
        "name": "Absolute purity claim ('100% natural', 'pure', 'chemical-free')",
        "patterns": [r"\b100\s?%\s?(natural|pure|organic|herbal|ayurvedic|safe|chemical[- ]free)\b",
                     r"\b(chemical|toxin|preservative)[- ]free\b", r"\ball[- ]natural\b"],
        "risk": "high",
        "asci": "Chapter I.1, I.4 (misleading by implication)",
        "other": "FSSAI (Advertising & Claims) Regulations 2018 — conditional claims ('natural', 'pure', 'fresh') for foods",
        "why": "Absolute words leave no room for any processed or synthetic ingredient; 'chemical-free' is "
               "scientifically meaningless because everything is made of chemicals.",
        "evidence": "Full ingredient and processing record proving every ingredient meets the definition used; for food, the FSSAI criteria.",
        "rewrite": "Made with natural ingredients such as {ingredients} (state what is natural, don't claim the whole product is).",
    },
    {
        "id": "fssai-conditional",
        "name": "Conditional food descriptor ('fresh', 'pure', 'traditional', 'original', 'authentic', 'real')",
        "patterns": [r"\b(farm[- ]fresh|fresh|pure|traditional|authentic|original|genuine|real)\b"],
        "risk": "medium",
        "asci": "Chapter I.1",
        "other": "FSSAI (Advertising & Claims) Regulations 2018 — conditional claims",
        "why": "For food products these words are only allowed when FSSAI's conditions are met; in a brand name "
               "they need the prescribed disclaimer.",
        "evidence": "Proof the product meets the FSSAI condition for the word used (e.g. unprocessed for 'fresh').",
        "rewrite": "Describe the specific process instead, e.g. 'packed within 24 hours of milking'.",
        "food_only": True,
    },
    {
        "id": "clinical-efficacy",
        "name": "Clinical / scientific efficacy claim",
        "patterns": [r"\bclinically (proven|tested|shown)\b", r"\bscientifically (proven|tested)\b", r"\bdermatologically tested\b",
                     r"\bkills? 99\.?9+\s?%", r"\b\d{2,3}\s?%\s?(more|less|reduction|improvement|whiter|stronger|faster)\b",
                     r"\bin (just )?\d+ (days|weeks|minutes|hours)\b"],
        "risk": "high",
        "asci": "Chapter I.1, I.2; Guidelines on Disclaimers",
        "other": "Drugs & Cosmetics Rules for cosmetics; CCPA Guidelines 2022",
        "why": "Numbers and 'proven' signal hard evidence. The test must be on this product, in conditions like real use, "
               "and the disclaimer can't contradict the headline.",
        "evidence": "Study on the finished product: protocol, sample, duration, endpoint, lab/CRO, date; disclaimer in same language and legible.",
        "rewrite": "Shows {x}% {benefit} after {period} of daily use* — *[lab] study on {n} users, [date].",
    },
    {
        "id": "cure-treatment",
        "name": "Cure / treatment / disease claim",
        "patterns": [r"\b(cure|cures|cured|heal|heals|treat|treats|prevent|prevents|reverses?)\b.*\b(diabetes|cancer|hair ?fall|baldness|arthritis|obesity|infertility|blood pressure|covid|disease|infection|immunity)\b",
                     r"\b(boosts?|builds?|increases?) immunity\b", r"\bpermanent(ly)? (cure|solution|removal)\b"],
        "risk": "high",
        "asci": "Chapter I.1, III.4 (advertising that breaks the law)",
        "other": "Drugs & Magic Remedies (Objectionable Advertisements) Act 1954; FSSAI rules on health claims",
        "why": "Disease and cure claims can fall under the DMR Act, which ASCI enforces through Chapter III.4. "
               "Food and cosmetics generally cannot claim to treat or cure.",
        "evidence": "Usually cannot be fixed with evidence for food/cosmetics; requires the correct product licence and approvals.",
        "rewrite": "Remove the disease claim. Use a permitted function claim, e.g. 'contains Vitamin C, which supports normal immune function'.",
    },
    {
        "id": "superiority-comparative",
        "name": "Superiority / comparative claim",
        "patterns": [r"\b(better|stronger|whiter|faster|longer[- ]lasting) than\b", r"\b(ordinary|regular|other) (soaps?|toothpastes?|brands?|detergents?|oils?)\b",
                     r"\bthe best\b", r"\bunbeatable\b", r"\bunlike others\b"],
        "risk": "medium",
        "asci": "Chapter I.1; Chapter IV (fair competition, comparisons, no denigration)",
        "other": "Trade-mark law where a rival is identifiable",
        "why": "Comparisons must be like-for-like and verifiable, and must not unfairly denigrate a competitor or a whole category.",
        "evidence": "Head-to-head test against named or representative products, same conditions, current formulations.",
        "rewrite": "{x}% more {attribute} than [named product] in [lab] test, [date].",
    },
    {
        "id": "green",
        "name": "Environmental / green claim",
        "patterns": [r"\b(eco[- ]friendly|environment[- ]friendly|planet[- ]friendly|sustainable|green|carbon[- ]neutral|net[- ]zero|biodegradable|plastic[- ]free|recyclable)\b"],
        "risk": "medium",
        "asci": "Chapter I; Guidelines for Environmental/Green Claims",
        "other": "CCPA Guidelines for Prevention and Regulation of Greenwashing (2024)",
        "why": "Absolute green claims imply no environmental impact and need a high level of substantiation; they must say which part (pack or product) and how much.",
        "evidence": "Life-cycle or third-party certification for the specific attribute; scope (pack vs product) stated.",
        "rewrite": "Pack made with {x}% recycled plastic (certified by [body]).",
    },
    {
        "id": "free-guarantee",
        "name": "'Free', 'guaranteed' or 'zero' claim",
        "patterns": [r"\b(guaranteed|guarantee)\b", r"\b(zero|0)\s?(sugar|fat|calories|side[- ]effects?)\b", r"\bsugar[- ]free\b",
                     r"\bno side[- ]effects?\b", r"\bfree\b"],
        "risk": "medium",
        "asci": "Chapter I.1, I.4; Guidelines on Disclaimers",
        "other": "CCPA Guidelines 2022 ('free' claims); FSSAI nutrient-content criteria for 'zero/free'",
        "why": "'Free' cannot hide a condition; 'zero sugar' must meet FSSAI thresholds; 'no side effects' is almost never provable.",
        "evidence": "Offer terms shown clearly; nutrient analysis against FSSAI thresholds; safety data.",
        "rewrite": "Spell out the condition next to the claim, in the same language and readable size.",
    },
    # ---- Added in rule set 2026.12, written ONLY from pre-2019 ASCI decisions (the dev split). ----
    {
        "id": "health-disease",
        "name": "Health or disease reference (diabetes, cancer, heart, weight, blood sugar…)",
        "patterns": [r"\b(diabet\w*|blood sugar|blood pressure|cancers?|cardio\w*|heart (problems?|care|disease)|cholesterol|obesity|"
                     r"weight loss|manage weight|immun\w*|ailments?|deworm\w*|dengue|disease\w*|cavit(y|ies)|prostate|diarrh\w*|infection\w*)\b"],
        "risk": "high",
        "asci": "Chapter I.1, III.4; Guidelines on Advertising of Foods & Beverages",
        "other": "Drugs & Magic Remedies Act 1954; FSSAI rules on health claims",
        "why": "Any link to a disease or a health outcome is a health claim. Food and cosmetics need approved, product-specific evidence, and many such claims are not allowed at all.",
        "evidence": "Product-specific clinical evidence and the regulatory approval that permits the claim; often the claim must be removed.",
        "rewrite": "Use a permitted nutrient-function claim, e.g. 'contains Vitamin A, which supports normal vision'.",
    },
    {
        "id": "efficacy-function",
        "name": "Product efficacy claim (reduces, removes, protects, stops, grows…)",
        "patterns": [r"\b(reduces?|reduced|removes?|protects?|protection|prevents?|preventing|repairs?|fights?|fighting|boost(s|er)?|"
                     r"controls?|strengthens?|heals?|lightens?|whitens?|brightens?|bright|fairer|fairness|stops?|grow(s|ing)?|"
                     r"purifies|kills?|absorbs?|reaches|younger|tight)\b",
                     r"\bhair ?fall\b", r"\bdandruff\b", r"\bspf[- ]?\d+\b", r"\bwon'?t come back\b",
                     r"\bno (burning|itching|redness|cavities|dandruff|germs?|bacteria)\b", r"\b(germs?|bacteria\w*|antibac\w*)\b"],
        "risk": "medium",
        "asci": "Chapter I.1 (substantiation)",
        "other": "Drugs & Cosmetics Rules for cosmetics",
        "why": "A statement about what the product does is an objective claim. ASCI expects test data on the finished product, under normal-use conditions.",
        "evidence": "Efficacy test on the finished product in normal use; protocol, sample, duration, lab and date.",
        "rewrite": "State the tested result and its conditions, e.g. 'helps reduce visible dandruff with regular use*' plus the study details.",
    },
    {
        "id": "quantified",
        "name": "Number, multiplier or survey statistic (2x, 10x, 95%, 9 out of 10)",
        "patterns": [r"\b\d+(\.\d+)?\s?(%|percent|per cent)", r"\b\d+(\.\d+)?\s?x\b", r"\b\d+ (out of|in) \d+\b", r"\bin a (study|survey)\b"],
        "risk": "medium",
        "asci": "Chapter I.1, I.2; Guidelines on Disclaimers",
        "other": "",
        "why": "A number tells consumers something was measured. ASCI asks for the study, the comparison base, and a legible source and date in the ad.",
        "evidence": "The study or data behind the number, the comparison base (versus what), and the source and date shown in the ad.",
        "rewrite": "Add the base and source: '2x more foam than [product] in [lab] test, [date]*'.",
    },
    {
        "id": "superlative",
        "name": "Superlative or 'better' claim (best, better, healthier, most powerful, only)",
        "patterns": [r"\b(better|best|healthier|safest|strongest|most \w+|favourite|favorite|first)\b", r"^\s*only\b", r"\bonly \w+ (gives|which|that)\b"],
        "risk": "medium",
        "asci": "Chapter I.1; Chapter IV (comparisons)",
        "other": "",
        "why": "Superlatives and 'better' compare you with every alternative. Unless clearly puffery, ASCI expects comparative evidence.",
        "evidence": "Comparative data against the products or category implied, with the basis stated.",
        "rewrite": "Make it specific and sourced, or turn it into clear puffery about taste or experience.",
    },
    {
        "id": "natural-word",
        "name": "'Natural', 'herbal', 'organic' or 'ayurvedic' descriptor",
        "patterns": [r"\b(natural|naturally|naturals?|herbal|herbs|organic|ayurvedic)\b"],
        "risk": "medium",
        "asci": "Chapter I.1, I.4 (misleading by implication)",
        "other": "FSSAI conditions for 'natural'; organic certification rules",
        "why": "These words imply the whole product is natural or organic. ASCI has upheld such claims when only some ingredients qualify.",
        "evidence": "Ingredient and processing records, and certification where the term is regulated (organic).",
        "rewrite": "Name what is natural: 'with natural clove oil', not 'natural toothpaste'.",
    },
    {
        "id": "food-moderation-denigration",
        "name": "Food ad that encourages over-eating, replaces meals, or disparages other food",
        "patterns": [r"\bbinge\b", r"\beat what (you|they) love\b", r"\bevery meal\b", r"\b(complete|sampoorn)\s+(meal|aahar|food|nutrition)\b",
                     r"\bdon'?t buy\b", r"\bpoison\b", r"\badulterat\w*", r"\bhigh in (protein|fibre|fiber)\b", r"\brich (in|source of)\b"],
        "risk": "medium",
        "asci": "Guidelines on Advertising of Foods & Beverages; Chapter IV",
        "other": "FSSAI nutrient-content claim conditions",
        "why": "ASCI's food guidelines bar ads that encourage excess, imply meal replacement, or disparage other foods; nutrient-content words must meet FSSAI thresholds.",
        "evidence": "Nutrient analysis per serving against FSSAI thresholds; for comparisons, data on the products disparaged.",
        "rewrite": "Describe the product positively without excess or knocking other food; state nutrients per serving.",
    },
]

RISK_ORDER = {"high": 0, "medium": 1, "low": 2}


def check_claim(text, is_food=False, rules=None):
    """Return the list of rules a single claim triggers (deterministic pass).
    `rules` lets the guideline re-scan run a newer rule set against old claims."""
    t = text.lower()
    hits = []
    for r in (rules or RULES):
        if r.get("food_only") and not is_food:
            continue
        if any(re.search(p, t) for p in r["patterns"]):
            hits.append(r)
    return sorted(hits, key=lambda r: RISK_ORDER[r["risk"]])


def overall_risk(hits):
    if not hits:
        return "low"
    return hits[0]["risk"]


if __name__ == "__main__":
    for c in ["India's No. 1 toothpaste brand", "100% natural herbal hair oil that stops hair fall in 2 weeks",
              "Recommended by dentists", "Tastes great with chai"]:
        hs = check_claim(c)
        print(overall_risk(hs).ljust(7), c, "->", [h["id"] for h in hs])
