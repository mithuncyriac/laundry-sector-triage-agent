#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Washmen & The Finery: what customers complain about, and whether it is getting worse.

    python analyse.py            # prints the report
    python analyse.py --json     # also writes data/findings.json

Inputs (produced by collect_appstore.py and collect_play.py):
    data/appstore_reviews.csv
    data/play_reviews.csv

Method, and why each step is here:

  1. Pool both stores. Different reviewers, same operation.
  2. Code each review against keyword dictionaries, one per failure mode. A review can
     carry more than one code; nothing is forced into a single bucket.
  3. VALIDATE THE DICTIONARY BEFORE USING IT. If the codes are real, 1-star reviews
     must carry far more complaint codes than 5-star reviews. If that gap is small,
     the dictionary is noise and every number after it is worthless. The check runs
     first and prints PASS or FAIL.
  4. Only then: volume, rating mix and category share over time, and which category
     is rising fastest in the recent window against its own history.
  5. Support responsiveness from Play's developer replies.

Everything here is counts and shares on a self-selected sample. No significance test
is claimed, because reviewers are not a random sample of customers and the sample is
small once split by year. Treat every number as a pointer to go and look, not proof.
"""

import argparse
import csv
import json
import os
import re
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ---------------------------------------------------------------------------
# Failure-mode dictionaries. Word-boundary matched, lowercased.
# ---------------------------------------------------------------------------
CATEGORIES = {
    "late_or_noshow": [
        r"late", r"delay", r"delayed", r"never (came|arrived|showed)", r"didn.?t (come|arrive|show)",
        r"no.?show", r"still waiting", r"kept waiting", r"waited", r"waiting",
        r"resched", r"postpone", r"on time", r"not on time", r"overdue", r"missed the",
        r"cancel(l?ed)? (my )?(pickup|pick.?up|order|collection)",
    ],
    "missing_or_lost": [
        r"missing", r"lost", r"never return", r"didn.?t return", r"not return",
        r"stolen", r"disappear", r"short of", r"one item less", r"item.{0,12}missing",
    ],
    "damaged": [
        r"damag", r"ruin", r"torn", r"\btear\b", r"shrunk", r"shrink", r"\bburn",
        r"discolo", r"faded", r"destroy", r"spoil", r"hole in", r"button.{0,10}(broke|missing)",
    ],
    "billing_or_price": [
        r"overcharg", r"over.?charg", r"refund", r"expensive", r"\bprice", r"pricey",
        r"double charg", r"charged (me )?twice", r"invoice", r"\bbilling", r"rip.?off",
        r"too much money", r"\bcostly", r"not worth the",
    ],
    "app_or_tech": [
        r"\bapp (crash|keeps|does|is|won.?t|not work)", r"crash", r"\bbug\b", r"log ?in",
        r"\botp\b", r"password", r"update the app", r"app.{0,12}(slow|broken|useless)",
        r"freeze", r"error message", r"can.?t book", r"cannot book", r"glitch",
    ],
    "support_unresponsive": [
        r"no (response|reply|answer)", r"never (replied|responded|answered)",
        r"customer (service|support|care)", r"\bsupport\b", r"no one (called|answered|replied)",
        r"ignor", r"\brude\b", r"unprofessional", r"complain", r"chat.{0,15}(no|useless|bot)",
    ],
    "clean_quality": [
        r"still dirty", r"not clean", r"wasn.?t clean", r"smell", r"odou?r",
        r"wrinkl", r"not iron", r"badly iron", r"poor(ly)? (clean|wash|iron)",
        r"stain.{0,15}(still|not removed|remain)", r"worse than",
    ],
}
COMPILED = {k: [re.compile(p) for p in v] for k, v in CATEGORIES.items()}

BRAND_FINERY = re.compile(r"finery")


def code(text):
    t = (text or "").lower()
    return {c for c, pats in COMPILED.items() if any(p.search(t) for p in pats)}


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------
def load():
    rows = []
    ap = os.path.join(DATA, "appstore_reviews.csv")
    with open(ap, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "src": "appstore", "date": r["date"][:10], "rating": int(r["rating"]),
                "text": (r["title"] + ". " + r["content"]).strip(),
                "version": r["version"], "replied": None,
                "reply_date": "", "country": r["country"],
            })
    pp = os.path.join(DATA, "play_reviews.csv")
    with open(pp, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "src": "play", "date": str(r["date"])[:10], "rating": int(r["score"]),
                "text": r["content"] or "", "version": r["version"],
                "replied": bool((r.get("reply_text") or "").strip()),
                "reply_date": str(r.get("reply_date") or "")[:10], "country": "ae",
            })
    for r in rows:
        r["year"] = r["date"][:4]
        r["ym"] = r["date"][:7]
        r["codes"] = code(r["text"])
        r["neg"] = r["rating"] <= 2
        r["finery"] = bool(BRAND_FINERY.search((r["text"] or "").lower()))
    return [r for r in rows if r["date"]]


# ---------------------------------------------------------------------------
# Step 3: validate the dictionary before believing anything it says
# ---------------------------------------------------------------------------
def validate(rows):
    one = [r for r in rows if r["rating"] == 1]
    five = [r for r in rows if r["rating"] == 5]
    p1 = sum(1 for r in one if r["codes"]) / len(one) if one else 0
    p5 = sum(1 for r in five if r["codes"]) / len(five) if five else 0
    ratio = (p1 / p5) if p5 else float("inf")
    ok = p1 > 0.60 and ratio >= 1.8
    return {
        "one_star_n": len(one), "five_star_n": len(five),
        "one_star_coded_pct": round(100 * p1, 1),
        "five_star_coded_pct": round(100 * p5, 1),
        "ratio": round(ratio, 2) if ratio != float("inf") else None,
        "pass": ok,
    }


def pct(n, d):
    return round(100.0 * n / d, 1) if d else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows = load()
    rows.sort(key=lambda r: r["date"])
    out = {}

    print("=" * 78)
    print("WASHMEN & THE FINERY - PUBLIC REVIEW TEARDOWN")
    print("=" * 78)
    print("Reviews pooled: %d  (App Store %d, Play %d)"
          % (len(rows), sum(r["src"] == "appstore" for r in rows),
             sum(r["src"] == "play" for r in rows)))
    print("Window: %s to %s" % (rows[0]["date"], rows[-1]["date"]))
    out["n"] = len(rows)
    out["window"] = [rows[0]["date"], rows[-1]["date"]]

    # --- 1. dictionary validation -----------------------------------------
    v = validate(rows)
    out["validation"] = v
    print("\n--- STEP 1: DOES THE DICTIONARY WORK? ----------------------------------")
    print("  1-star reviews carrying >=1 failure code: %.1f%% (n=%d)"
          % (v["one_star_coded_pct"], v["one_star_n"]))
    print("  5-star reviews carrying >=1 failure code: %.1f%% (n=%d)"
          % (v["five_star_coded_pct"], v["five_star_n"]))
    print("  ratio %.2fx -> %s" % (v["ratio"], "PASS" if v["pass"] else "FAIL"))
    if not v["pass"]:
        print("  Dictionary does not separate happy from unhappy. STOP: do not use the")
        print("  category numbers below; rewrite the dictionary first.")

    # --- 2. volume and rating mix by year ---------------------------------
    print("\n--- STEP 2: VOLUME AND RATING MIX BY YEAR ------------------------------")
    by_year = defaultdict(list)
    for r in rows:
        by_year[r["year"]].append(r)
    print("  year    n   1-star   5-star   mean")
    yearly = {}
    for y in sorted(by_year):
        g = by_year[y]
        ones = sum(1 for r in g if r["rating"] == 1)
        fives = sum(1 for r in g if r["rating"] == 5)
        mean = sum(r["rating"] for r in g) / len(g)
        yearly[y] = {"n": len(g), "one_pct": pct(ones, len(g)),
                     "five_pct": pct(fives, len(g)), "mean": round(mean, 2)}
        print("  %s  %3d   %5.1f%%   %5.1f%%   %.2f"
              % (y, len(g), pct(ones, len(g)), pct(fives, len(g)), mean))
    out["yearly"] = yearly

    # --- 3. what the complaints are about ---------------------------------
    negs = [r for r in rows if r["neg"]]
    print("\n--- STEP 3: WHAT THE %d NEGATIVE REVIEWS (1-2 STAR) ARE ABOUT ----------"
          % len(negs))
    tot = Counter()
    for r in negs:
        for c in r["codes"]:
            tot[c] += 1
    uncoded = sum(1 for r in negs if not r["codes"])
    print("  (a review can carry more than one code)")
    for c, n in tot.most_common():
        print("  %-22s %3d   %5.1f%% of negative reviews" % (c, n, pct(n, len(negs))))
    print("  %-22s %3d   %5.1f%%" % ("[no code matched]", uncoded, pct(uncoded, len(negs))))
    out["negative_n"] = len(negs)
    out["category_counts"] = dict(tot)
    out["uncoded_negative"] = uncoded

    # --- 4. which category is rising --------------------------------------
    print("\n--- STEP 4: WHICH CATEGORY IS RISING -----------------------------------")
    recent_years = [y for y in sorted(by_year) if y >= "2024"]
    early_years = [y for y in sorted(by_year) if "2019" <= y < "2024"]
    rec = [r for r in rows if r["year"] in recent_years and r["neg"]]
    ear = [r for r in rows if r["year"] in early_years and r["neg"]]
    print("  early window %s-%s: %d negative reviews"
          % (early_years[0] if early_years else "-",
             early_years[-1] if early_years else "-", len(ear)))
    print("  recent window %s-%s: %d negative reviews"
          % (recent_years[0] if recent_years else "-",
             recent_years[-1] if recent_years else "-", len(rec)))
    print("  category                early%%   recent%%   change")
    shifts = {}
    for c in CATEGORIES:
        e = pct(sum(1 for r in ear if c in r["codes"]), len(ear))
        n = pct(sum(1 for r in rec if c in r["codes"]), len(rec))
        shifts[c] = {"early_pct": e, "recent_pct": n, "change_pp": round(n - e, 1)}
        print("  %-22s %6.1f   %7.1f   %+6.1f pp" % (c, e, n, n - e))
    out["shift"] = shifts
    out["shift_windows"] = {"early": early_years, "recent": recent_years,
                            "early_n": len(ear), "recent_n": len(rec)}

    # --- 5. support responsiveness ----------------------------------------
    play = [r for r in rows if r["src"] == "play"]
    play_neg = [r for r in play if r["neg"]]
    replied = sum(1 for r in play if r["replied"])
    replied_neg = sum(1 for r in play_neg if r["replied"])
    print("\n--- STEP 5: DOES ANYONE ANSWER? (Play developer replies) ---------------")
    print("  all Play reviews replied to:      %3d of %3d   %5.1f%%"
          % (replied, len(play), pct(replied, len(play))))
    print("  NEGATIVE Play reviews replied to: %3d of %3d   %5.1f%%"
          % (replied_neg, len(play_neg), pct(replied_neg, len(play_neg))))
    out["reply"] = {"play_n": len(play), "replied": replied,
                    "reply_pct": pct(replied, len(play)),
                    "play_neg_n": len(play_neg), "replied_neg": replied_neg,
                    "reply_neg_pct": pct(replied_neg, len(play_neg))}

    # --- 6. the two brands share one listing ------------------------------
    fin = [r for r in rows if r["finery"]]
    print("\n--- STEP 6: THE FINERY INSIDE THE WASHMEN LISTING ----------------------")
    print("  reviews naming 'Finery': %d of %d (%.1f%%)" % (len(fin), len(rows), pct(len(fin), len(rows))))
    if fin:
        fm = sum(r["rating"] for r in fin) / len(fin)
        rest = [r for r in rows if not r["finery"]]
        rm = sum(r["rating"] for r in rest) / len(rest)
        print("  mean rating when Finery named: %.2f   everyone else: %.2f" % (fm, rm))
        out["finery"] = {"n": len(fin), "mean": round(fm, 2), "other_mean": round(rm, 2)}
    else:
        out["finery"] = {"n": 0}

    # --- 7. recent months -------------------------------------------------
    print("\n--- STEP 7: LAST 12 MONTHS WITH ANY REVIEWS ----------------------------")
    ym = defaultdict(list)
    for r in rows:
        ym[r["ym"]].append(r)
    for m in sorted(ym)[-12:]:
        g = ym[m]
        print("  %s  n=%2d  mean %.2f  1-star %4.1f%%"
              % (m, len(g), sum(x["rating"] for x in g) / len(g),
                 pct(sum(1 for x in g if x["rating"] == 1), len(g))))
    out["last_month_seen"] = sorted(ym)[-1]

    print("\n" + "=" * 78)
    print("LIMITS: self-selected reviewers, not customers. No order id, city, facility")
    print("or service line in any public review. Washmen and The Finery share one app")
    print("listing. Written reviews skew harsher than the star-only ratings that set")
    print("the public average. Counts only; no significance claimed.")
    print("=" * 78)

    if args.json:
        with open(os.path.join(DATA, "findings.json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
        print("\nwrote data/findings.json")


if __name__ == "__main__":
    main()
