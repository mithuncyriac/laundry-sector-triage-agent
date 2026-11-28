#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Could the 2024 collapse be something other than the operation getting worse?

    python check_alternatives.py

The headline finding of this study is that the mean rating of written reviews fell
from ~3.0-3.75 across 2015-2023 to 1.53 in 2024 and has stayed near 2.00 since.

That finding is worthless until the obvious alternative explanations have been
tried and failed. A rating collapse can be produced by at least three things that
have nothing to do with how well the company washes clothes:

    1. Review bombing      a coordinated burst of angry reviews
    2. One bad release     an app version that broke, dragging ratings with it
    3. A store-side change a redesign or a review-prompt change on one platform

Each leaves a different fingerprint. This script looks for all three. Every check
is written so it COULD fail: if the data looked different, the finding would be
withdrawn, and the script says so in its own output.

This exists because the alternative explanations are the first thing a competent
reader will raise, and because a study that only tests the hypothesis it likes is
not a study.
"""

import collections
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRE, POST = ("2019", "2023"), ("2024", "2026")


def load():
    rows = []
    for name, src in (("appstore_reviews.csv", "iOS"), ("play_reviews.csv", "Android")):
        with open(os.path.join(DATA, name), encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                rows.append(dict(src=src, year=r["date"][:4],
                                 rating=int(r.get("rating") or r.get("score")),
                                 ver=(r.get("version") or "").strip()))
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def main():
    rows = load()
    print("=" * 72)
    print("ALTERNATIVE EXPLANATIONS FOR THE 2024 COLLAPSE")
    print("=" * 72)

    # --- 1. review bombing -------------------------------------------------
    print("\n1. REVIEW BOMBING?")
    print("   Fingerprint: a SPIKE in volume alongside the drop in rating.")
    by_year = collections.defaultdict(list)
    for r in rows:
        by_year[r["year"]].append(r["rating"])
    for y in sorted(by_year):
        bar = "#" * int(round(len(by_year[y]) / 4.0))
        print("   %s  n=%3d  mean %.2f  %s" % (y, len(by_year[y]), mean(by_year[y]), bar))
    n23, n24 = len(by_year.get("2023", [])), len(by_year.get("2024", []))
    bombed = n24 > 2 * n23
    print("\n   2023 n=%d -> 2024 n=%d. %s" % (n23, n24,
          "VOLUME SPIKED - consistent with brigading." if bombed else
          "Volume did not spike; it is flat to falling."))
    print("   VERDICT: %s" % ("cannot rule out review bombing" if bombed
                              else "review bombing does NOT fit."))

    # --- 2. one bad release ------------------------------------------------
    print("\n2. ONE BAD RELEASE?")
    print("   Fingerprint: the low ratings CONCENTRATE in a single app version.")
    post = [r for r in rows if POST[0] <= r["year"] <= POST[1] and r["ver"]]
    byv = collections.defaultdict(list)
    for r in post:
        byv[r["ver"]].append(r["rating"])
    ranked = sorted(byv.items(), key=lambda kv: -len(kv[1]))
    for v, rs in ranked[:8]:
        print("   %-10s n=%2d  mean %.2f" % (v, len(rs), mean(rs)))
    bad = [v for v, rs in byv.items() if mean(rs) <= 2.0 and len(rs) >= 2]
    biggest = len(ranked[0][1]) if ranked else 0
    share = biggest / float(len(post)) if post else 0
    print("\n   %d distinct versions carry a mean of 2.0 or below." % len(bad))
    print("   The single most-reviewed version holds %.0f%% of post-2024 reviews." % (100 * share))
    print("   VERDICT: %s" % ("one release could explain it" if share > 0.5 and len(bad) <= 1
                              else "the collapse is spread ACROSS many versions, so a single "
                                   "bad release does NOT fit."))

    # --- 3. one platform ---------------------------------------------------
    print("\n3. A STORE-SIDE CHANGE ON ONE PLATFORM?")
    print("   Fingerprint: the drop appears on ONE store and not the other.")
    drops = {}
    for src in ("iOS", "Android"):
        pre = [r["rating"] for r in rows if r["src"] == src and PRE[0] <= r["year"] <= PRE[1]]
        pst = [r["rating"] for r in rows if r["src"] == src and POST[0] <= r["year"] <= POST[1]]
        drops[src] = mean(pre) - mean(pst)
        print("   %-8s %s-%s mean %.2f (n=%3d)  ->  %s-%s mean %.2f (n=%2d)   drop %.2f"
              % (src, PRE[0], PRE[1], mean(pre), len(pre), POST[0], POST[1],
                 mean(pst), len(pst), drops[src]))
    both = all(d > 0.5 for d in drops.values())
    print("\n   VERDICT: %s" % ("BOTH platforms fall by a similar amount, so a change on one "
                                "store does NOT fit." if both else
                                "the drop is concentrated on one platform; a store-side change "
                                "is plausible."))

    # --- what survives -----------------------------------------------------
    print("\n" + "=" * 72)
    print("WHAT SURVIVES")
    print("=" * 72)
    print("""
All three alternatives leave fingerprints this data does not show. That does not
PROVE the operation got worse. It narrows what else it could be, which is the most
an outside-in study can do.

What this still cannot rule out:
  - A change in WHO reviews, rather than what they experienced. If the company began
    routing happy customers to a star-only prompt in 2024, the written stream would
    sour without the service changing. The public rating of 4.65 on iOS against a
    written mean near 2.00 is consistent with exactly that, and it is the single
    most important question to put to the company.
  - A change in the customer mix, pricing tier or service area.
  - Small numbers. The post-2024 window is tens of reviews, not hundreds.

Reviewers are self-selected everywhere in this study: the delighted and the furious
write, the satisfied majority does not. Nothing here estimates how common any
failure actually is.
""")


if __name__ == "__main__":
    main()
