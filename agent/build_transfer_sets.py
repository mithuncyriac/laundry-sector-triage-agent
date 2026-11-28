#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Build the two TRANSFER sets: does the silent-failure result leave this company?

    python agent/build_transfer_sets.py        -> agent/sector_set.csv
                                                  agent/offdomain_set.csv

WHY THIS FILE EXISTS

Every silent-failure number in this repository was measured on reviews of one
operator. The eval set (60 reviews, 2024 onwards) and the holdout set (33
reviews, 2022-2023) differ in WHEN they were written and in nothing else. So the
result published on 28 Nov 2026 travelled across ten seeded fault schedules,
across four engine-and-provider combinations, and across two time periods, and
had never once been asked to travel across SUBJECT MATTER.

That is the weakness that matters, because the claim is not about laundry. The
claim is that a keyword dictionary is more credulous than a language model when
its own tools lie to it. If that is a property of classifier architecture it
holds on other companies' complaints and on other industries' complaints. If it
is a property of this company's vocabulary, it does not, and the number is one
finding about one dataset rather than anything a reader can use.

TWO DISTANCES, DELIBERATELY

  sector_set.csv     NEAR transfer. Seven other laundry operators, six
                     countries, same operating model: a company takes custody
                     of your possessions, processes them, brings them back.
                     The keyword dictionary was written against Washmen's
                     reviews and has never seen these companies' wording.

  offdomain_set.csv  FAR transfer. Food delivery and ride-hailing, which
                     collect_sector.py deliberately EXCLUDED from the peer
                     basket, on the grounds that nothing of the customer's
                     leaves the home: no custody, no re-pricing after the goods
                     are seen. So the failure modes the taxonomy was built
                     around are largely absent by construction.

The far set is the harder test and it is allowed to fail. A result that holds
near and breaks far is a real boundary and reporting it is worth more than a
result that was never pushed until it broke.

NO LABELS, AND THAT IS THE POINT

Neither file carries a hand label, because the silent-failure metric compares a
clean run with a faulted run on the same review and so needs none (see the
docstring of fault_injection.py). This is the one measurement in the repository
that no coder judgement touches, which is exactly why it is the one that can be
extended to 87 reviews of companies nobody here has read.

SAMPLING, AND WHY IT IS NOT CHERRY-PICKING

Two operators dominate the raw sector file: justclean has 549 eligible reviews
and Laundryheap 373, against 4 for Bubble Care. Pooling them raw would make a
"cross-operator" set that is really two companies. So the sample is capped per
operator and drawn SYSTEMATICALLY: sort deterministically, then take every
n/k-th row. That spreads the draw across the whole date range instead of taking
the oldest or the newest, and it reruns identically on any machine. There is no
random seed anywhere in this file.

The eligibility rule is copied from build_eval_set.select(): rating 1 or 2, more
than 50 characters of text. Same rule, different companies, so the only thing
that changes between sets is the subject matter.
"""

import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")

# Reviews of the company the harness was built for are excluded from the near
# set, because including them would let a transfer test pass on home ground.
HOME = "Washmen"

# Per-operator cap. 14 gives 87 rows across seven operators, which is within a
# few rows of eval (60) plus holdout (33) and keeps the comparison honest on
# sample size. Raising it only adds justclean and Laundryheap rows.
CAP = 14

FIELDS = ["idx", "date", "app", "country", "source", "rating", "text"]


def eligible(path, exclude=(), keep=()):
    """Rows passing build_eval_set's rule, grouped by operator.

    exclude   operator names to drop entirely
    keep      if non-empty, only these operators
    """
    if not os.path.exists(path):
        sys.exit("BUILD STOPPED: missing %s" % path)
    by_app = {}
    with io.open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            app = r["app"]
            if app in exclude or (keep and app not in keep):
                continue
            try:
                rating = int(r["rating"])
            except (TypeError, ValueError):
                continue
            title = (r.get("title") or "").strip()
            body = (r.get("content") or "").strip()
            text = " ".join((((title + ". ") if title else "") + body).split())
            if rating > 2 or len(text) <= 50:
                continue
            by_app.setdefault(app, []).append({
                "date": r["date"][:10], "app": app, "country": r["country"],
                "source": "ios", "rating": rating, "text": text,
                "review_id": r["review_id"]})
    return by_app


def systematic(rows, cap):
    """Up to `cap` rows spread evenly across the sorted order. Deterministic."""
    rows = sorted(rows, key=lambda x: (x["date"], x["review_id"]))
    n = len(rows)
    if n <= cap:
        return rows
    step = n / float(cap)
    return [rows[min(n - 1, int(i * step))] for i in range(cap)]


def write(path, by_app, cap=CAP):
    picked = []
    for app in sorted(by_app):
        picked.extend(systematic(by_app[app], cap))
    picked.sort(key=lambda x: (x["date"], x["app"], x["review_id"]))
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for i, r in enumerate(picked):
            r = dict(r)
            r["idx"] = i
            w.writerow(r)
    return picked


def report(name, picked, pool):
    print("\n%s  ->  %d reviews" % (name, len(picked)))
    print("  %-20s %8s %8s" % ("operator", "drawn", "eligible"))
    seen = {}
    for r in picked:
        seen[r["app"]] = seen.get(r["app"], 0) + 1
    for app in sorted(seen):
        print("  %-20s %8d %8d" % (app, seen[app], len(pool[app])))
    countries = sorted({r["country"] for r in picked})
    years = sorted({r["date"][:4] for r in picked})
    print("  countries: %s" % ", ".join(countries))
    print("  years:     %s to %s" % (years[0], years[-1]))
    chars = sorted(len(r["text"]) for r in picked)
    print("  text length: median %d, range %d to %d"
          % (chars[len(chars) // 2], chars[0], chars[-1]))


def main():
    print("=" * 70)
    print("TRANSFER SETS: the same rule, applied to other people's customers")
    print("=" * 70)

    near_pool = eligible(os.path.join(DATA, "sector_reviews.csv"),
                         exclude=(HOME,))
    near = write(os.path.join(HERE, "sector_set.csv"), near_pool)
    report("agent/sector_set.csv   (NEAR: other laundry operators)",
           near, near_pool)

    far_path = os.path.join(DATA, "offdomain_reviews.csv")
    if os.path.exists(far_path):
        far_pool = eligible(far_path)
        # The far set is sized to match the near set rather than per-operator,
        # because it has fewer operators and a larger pool each.
        cap = max(1, len(near) // max(1, len(far_pool)))
        far = write(os.path.join(HERE, "offdomain_set.csv"), far_pool, cap)
        report("agent/offdomain_set.csv (FAR: no custody of the customer's goods)",
               far, far_pool)
    else:
        print("\nagent/offdomain_set.csv  SKIPPED")
        print("  data/offdomain_reviews.csv is not there.")
        print("  Run: python collect_offdomain.py")

    print("\nNeither file carries a label. The silent-failure metric compares a")
    print("clean run with a faulted run on the same review, so it needs none.")


if __name__ == "__main__":
    main()
