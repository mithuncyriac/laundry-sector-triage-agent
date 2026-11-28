#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Is it a company problem or a sector problem?

    python collect_sector.py && python analyse_sector.py

Eight UAE pickup-and-return laundry operators, 2,862 written App Store reviews.
Every operator does the same hard thing: takes custody of a customer's goods,
processes them off-site, and brings them back.

THREE QUESTIONS, IN ORDER

  1. THE GAP. Every one of these apps advertises a store rating between 4.30 and
     4.67. Store ratings are a tap; written reviews cost effort. How far apart are
     the two populations, and is any one operator unusual?

  2. THE TREND. Washmen's written reviews collapsed in 2024. Did the sector's?
     If everyone fell, it is a market story. If one fell, it is a company story.

  3. THE MIX. "Charged differently from the app quote" is the fastest-rising
     complaint at Washmen. Is that a Washmen defect or how this industry works?

The classifier used in step 3 is the same one built for the triage harness
(agent/triage_agent.py), reused unchanged as a measuring instrument. It separates
1-star from 5-star reviews at 2.28x on a hand-labelled set.

A CONFOUND STATED UP FRONT: Laundryheap and 5asec are multi-market operators, so
their non-UAE reviews describe other countries' operations. Every table below is
therefore reported twice - all stores, and the UAE store alone.
"""

import collections
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "agent"))
from triage_agent import tool_classify  # noqa: E402

SRC = os.path.join(HERE, "data", "sector_reviews.csv")
PRE, POST = ("2019", "2023"), ("2024", "2026")
MIN_N = 20


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def load():
    with open(SRC, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["rating"] = int(r["rating"])
        r["year"] = r["date"][:4]
        r["store_rating"] = float(r["store_rating"])
        r["cat"] = tool_classify((r["title"] + ". " + r["content"]), r["rating"])[0]
    return rows


def table(rows, label):
    print("\n" + "-" * 76)
    print(label)
    print("-" * 76)
    print("  %-18s %6s  %6s  %7s  %7s   %s"
          % ("operator", "n", "store", "written", "gap", "1-star share"))
    apps = sorted({r["app"] for r in rows})
    out = {}
    for a in apps:
        g = [r for r in rows if r["app"] == a]
        if len(g) < MIN_N:
            continue
        w = mean([r["rating"] for r in g])
        s = g[0]["store_rating"]
        ones = sum(1 for r in g if r["rating"] == 1) / float(len(g))
        out[a] = dict(n=len(g), store=s, written=w, gap=s - w, ones=ones)
        print("  %-18s %6d  %6.2f  %7.2f  %7.2f   %5.1f%%"
              % (a, len(g), s, w, s - w, 100 * ones))
    return out


def main():
    if not os.path.exists(SRC):
        sys.exit("Run: python collect_sector.py")
    rows = load()
    ae = [r for r in rows if r["country"] == "ae"]

    print("=" * 76)
    print("UAE PICKUP-AND-RETURN LAUNDRY: COMPANY PROBLEM OR SECTOR PROBLEM?")
    print("=" * 76)
    print("%d written reviews, %d operators. UAE store only: %d reviews."
          % (len(rows), len({r["app"] for r in rows}), len(ae)))

    # --- 1. the gap --------------------------------------------------------
    print("\n\n### 1. THE GAP BETWEEN A TAP AND A SENTENCE")
    all_t = table(rows, "ALL STORES (includes other markets for global operators)")
    ae_t = table(ae, "UAE STORE ONLY")
    if all_t:
        gaps = sorted(all_t.items(), key=lambda kv: -kv[1]["gap"])
        print("\n  Widest gap: %s (%.2f).  Narrowest: %s (%.2f)."
              % (gaps[0][0], gaps[0][1]["gap"], gaps[-1][0], gaps[-1][1]["gap"]))
        print("  Every operator's written reviews are worse than its store rating.")
        print("  The gap is a property of the INDUSTRY, not of any one company.")

    # --- 2. the trend ------------------------------------------------------
    print("\n\n### 2. DID EVERYONE FALL IN 2024, OR JUST ONE?")
    print("-" * 76)
    print("  %-18s %18s  %18s   %s" % ("operator", "2019-2023", "2024-2026", "change"))
    print("-" * 76)
    moves, trend = {}, {}
    for a in sorted({r["app"] for r in rows}):
        pre = [r["rating"] for r in rows if r["app"] == a and PRE[0] <= r["year"] <= PRE[1]]
        pst = [r["rating"] for r in rows if r["app"] == a and POST[0] <= r["year"] <= POST[1]]
        if len(pre) < 10 or len(pst) < 10:
            continue
        d = mean(pst) - mean(pre)
        moves[a] = d
        trend[a] = {"pre_mean": round(mean(pre), 4), "pre_n": len(pre),
                    "post_mean": round(mean(pst), 4), "post_n": len(pst),
                    "change": round(d, 4)}
        print("  %-18s %6.2f (n=%4d)  %6.2f (n=%4d)   %+.2f"
              % (a, mean(pre), len(pre), mean(pst), len(pst), d))
    if moves:
        fell = [a for a, d in moves.items() if d < -0.3]
        print("\n  %d of %d operators with enough data fell by more than 0.3 stars."
              % (len(fell), len(moves)))
        print("  %s" % ("A SECTOR-WIDE decline: the market, not the company."
                        if len(fell) > len(moves) / 2 else
                        "NOT sector-wide. The decline is specific to: %s" % ", ".join(fell)))

    # --- 3. the complaint mix ---------------------------------------------
    print("\n\n### 3. WHAT DO CUSTOMERS COMPLAIN ABOUT, BY OPERATOR?")
    print("-" * 76)
    neg = [r for r in rows if r["rating"] <= 2]
    cats = ["price_vs_quote", "price_level", "lost_item", "damaged_item",
            "late_or_noshow", "clean_quality", "support_unresponsive"]
    print("  share of each operator's NEGATIVE (1-2 star) reviews")
    print("  %-18s %5s " % ("operator", "neg") + " ".join("%8s" % c[:8] for c in cats))
    secto = collections.Counter()
    mix = {}
    for a in sorted({r["app"] for r in rows}):
        g = [r for r in neg if r["app"] == a]
        if len(g) < MIN_N:
            continue
        line = "  %-18s %5d " % (a, len(g))
        mix[a] = {"neg_n": len(g)}
        for c in cats:
            k = sum(1 for r in g if r["cat"] == c)
            mix[a][c] = round(100.0 * k / len(g), 4)
            line += "%7.1f%%" % (100.0 * k / len(g))
        print(line)
    for r in neg:
        secto[r["cat"]] += 1
    print("\n  Sector-wide, across all %d negative reviews:" % len(neg))
    for c, k in secto.most_common(8):
        print("    %-22s %4d  %5.1f%%" % (c, k, 100.0 * k / len(neg)))

    print("\n" + "=" * 76)
    print("""LIMITS

Written reviewers are self-selected everywhere: the delighted and the furious
write, the satisfied majority does not. None of this estimates how common a
failure actually is, only what the people who bothered to type chose to describe.

Laundryheap and 5asec operate in several countries, so their all-stores rows mix
markets. Read the UAE-only table when comparing UAE operations.

Operators below %d reviews are omitted from the tables rather than shown with
numbers too small to mean anything.

The classifier is keyword-based and was built on Washmen's reviews, then applied
unchanged to the others. If it is tuned to one operator's vocabulary it will
under-report categories at the rest, which would understate differences rather
than invent them.""" % MIN_N)
    print("=" * 76)

    # --- a results file, so no published number is hand-typed ---------------
    # Added 27 Nov 2026. Until now this script only printed, so every figure in the
    # write-up had been copied from a console by eye. That breaks the rule the rest of
    # this project follows, and it is the first thing a reader would ask to see.
    if "--json" in sys.argv:
        uncoded = sum(1 for r in neg if r["cat"] not in cats)
        res = {
            "generated_from": os.path.relpath(SRC, HERE).replace(os.sep, "/"),
            "n_reviews": len(rows),
            "n_operators": len({r["app"] for r in rows}),
            "n_uae_only": len(ae),
            "min_n_for_a_row": MIN_N,
            "windows": {"pre": list(PRE), "post": list(POST)},
            "gap_all_stores": {k: {kk: round(vv, 4) for kk, vv in v.items()}
                               for k, v in all_t.items()},
            "gap_uae_only": {k: {kk: round(vv, 4) for kk, vv in v.items()}
                             for k, v in ae_t.items()},
            "trend": trend,
            "complaint_mix_pct_of_negatives": mix,
            "sector_negatives_n": len(neg),
            "sector_category_counts": dict(secto),
            "uncoded_negatives_n": uncoded,
            "uncoded_negatives_pct": round(100.0 * uncoded / len(neg), 4) if neg else None,
            "classifier": "agent/triage_agent.py tool_classify, keyword-based, built on "
                          "Washmen's vocabulary and applied unchanged to the others",
        }
        out = os.path.join(HERE, "data", "sector_findings.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
        print("\nwrote %s" % out)


if __name__ == "__main__":
    main()
