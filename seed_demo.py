"""
Create a demo register for a FICTIONAL brand ("Brightora" toothpaste) so every v2 feature
has something to show. All brands, claims, reports and dates here are invented for the demo.

Run:  python seed_demo.py            (writes claimcheck.db next to this file)
"""
import datetime as dt
import os
import sys

import register as R

TODAY = dt.date.today()


def d(days):
    return (TODAY + dt.timedelta(days=days)).isoformat()


def seed(path="claimcheck.db"):
    if os.path.exists(path):
        os.remove(path)
    con = R.connect(path)
    A = {name: R.add_asset(con, name, ch, sku)["id"] for name, ch, sku in [
        ("Brightora 100 g pack", "pack", "BR-100"),
        ("Brightora 'Smile Bright' TV ad", "tv", ""),
        ("Brightora Amazon listing", "ecommerce", "BR-100"),
        ("Brightora creator campaign (Instagram)", "influencer", ""),
    ]}

    def claim(text, assets, evidence=None, status="approved", approve_note=""):
        c, _ = R.add_claim(con, text, category="Oral care", owner="Priya (brand)")
        for a in assets:
            R.link_usage(con, c["id"], A[a], actor="Priya (brand)")
        for e in evidence or []:
            R.attach_evidence(con, c["id"], *e, actor="Priya (brand)")
        if status != "draft":
            R.set_status(con, c["id"], "in_review", "Priya (brand)", "brand")
        if status in ("approved", "rejected"):
            R.set_status(con, c["id"], status, "Rahul (legal)", "legal", approve_note)
        return c["id"]

    claim("India's No. 1 toothpaste brand*", ["Brightora 100 g pack", "Brightora 'Smile Bright' TV ad", "Brightora Amazon listing"],
          [("Market share report, toothpaste, all-India (illustrative)", "market data", "Research agency (demo)", d(-160), d(20))])
    dentist = claim("Recommended by 8 out of 10 dentists surveyed*", ["Brightora 100 g pack", "Brightora creator campaign (Instagram)"],
                    [("Dentist survey, 400 practising dentists (illustrative)", "survey", "Survey agency (demo)", d(-400), d(45))])
    # Simulate time passing: the survey's validity has now ended, but the claim is still live.
    con.execute("UPDATE evidence SET valid_until=? WHERE claim_id=?", (d(-3), dentist))
    R.log(con, dentist, "system", "evidence expired", "Dentist survey validity ended")
    claim("Up to 90% fresher breath in lab tests*", ["Brightora 'Smile Bright' TV ad", "Brightora Amazon listing"],
          [("Breath-freshness lab study (illustrative)", "lab study", "Contract lab (demo)", d(-90), "")])
    claim("Fights 12 common oral problems", ["Brightora 100 g pack"])
    claim("Gentle enough for the whole family", ["Brightora 100 g pack", "Brightora creator campaign (Instagram)"])
    claim("Permanent solution for sensitivity", [], status="rejected",
          approve_note="Disease/cure-type promise; cannot be substantiated for a cosmetic toothpaste.")
    claim("Made with natural clove oil", [], status="in_review")

    R.add_competitor_claim(con, "Competitor A (fictional)", "Clinically proven to stop cavities forever", "TV", d(-10), "Oral care")
    R.add_competitor_claim(con, "Competitor B (fictional)", "India's most trusted toothpaste", "Pack", d(-25), "Oral care")
    R.add_competitor_claim(con, "Competitor C (fictional)", "Fresh breath you'll love", "Digital", d(-5), "Oral care")
    con.commit()
    return con


if __name__ == "__main__":
    seed(sys.argv[1] if len(sys.argv) > 1 else "claimcheck.db")
    print("Demo register created: claimcheck.db")
