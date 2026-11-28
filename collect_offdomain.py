#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
The apps collect_sector.py threw out, collected on purpose.

    python collect_offdomain.py        -> data/offdomain_reviews.csv

Standard library only, Apple's public customer-reviews feed, no API key.

WHY COLLECT THE EXCLUDED SET

collect_sector.py defines its peer basket by operating model and says so in
writing: every app in it "takes physical custody of a customer's possessions,
removes them from the home, processes them at a facility, and brings them back".
It then names what it excludes and why. Grocery, food and rides were excluded
because "nothing of the customer's leaves the home; no custody, no re-pricing".

That exclusion was right for the sector benchmark and it is exactly what makes
these apps useful for a different question. The triage taxonomy was derived from
custody failures: lost_item, damaged_item, price_vs_quote, late_or_noshow. On a
ride or a restaurant order most of those cannot happen. So if the fault-injection
result survives here, it is not a fact about laundry.

This is a NEGATIVE CONTROL in the strict sense: the subject matter the keyword
dictionary was written for is absent, so the dictionary should be at its worst,
and the comparison is allowed to break. A boundary found is a result. A boundary
never looked for is an assumption.

THE BASKET, AND HOW THE IDS WERE GOT

Resolved against Apple's public search API on 28 Nov 2026, country=ae,
entity=software, and the returned trackId and rating copied here rather than
typed from memory. collect_sector.py records that three of its eight ids were
wrong when first guessed, which is the reason this is done by API every time.

Ordered by distance from the laundry case, furthest first:

  Careem      rides. Nothing of the customer's is handled at all.
  talabat     restaurant and grocery delivery. Goods are handled, but they are
              the merchant's until they arrive, and they are consumed.
  instashop   grocery delivery. Same again, smaller and UAE-only.
  noon        e-commerce. The nearest of the four, because an order can be
              lost, damaged or mispriced. Included deliberately as the rung
              between the sector set and the rides case.
"""

import csv
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "offdomain_reviews.csv")

# (app id, short name, operating model, store rating, store n) read 28 Nov 2026
BASKET = [
    (592978487,  "Careem",    "ride hailing",      4.53, 164380),
    (451001072,  "talabat",   "food delivery",     4.58, 420459),
    (989276051,  "instashop", "grocery delivery",  4.68, 61649),
    (1269038866, "noon",      "e-commerce",        4.61, 760650),
]

# APPLE THROTTLES, AND IT THROTTLES BY ANSWERING 200 WITH AN EMPTY FEED.
#
# collect_sector.py already records that "Apple intermittently answers 200 with
# an EMPTY feed. Believing that once cost this project an entire country store."
# On 28 Nov 2026 this turned out to be a rate limit rather than an intermittent
# fault. A probe of thirteen app-and-storefront pairs returned 50 reviews for
# the first request and empty feeds for eleven of the remaining twelve,
# including Instagram and Amazon in the US store, which certainly have reviews,
# and justclean in the UAE store, which had returned 412 of them three days
# earlier. Nothing about those apps changed. The burst did.
#
# So this file is slow on purpose, and it draws from two storefronts and six
# pages rather than five and ten. Six pages is up to 300 reviews per
# storefront, and the transfer set needs 87 rows in total, so the narrower
# sweep costs nothing that matters and takes a quarter of the requests.
COUNTRIES = ["ae", "us"]
PAGES = range(1, 7)
GAP = 4.0                               # seconds between requests
BACKOFF = (4, 8, 16, 32, 60)            # after an empty or failed page
URL = ("https://itunes.apple.com/{c}/rss/customerreviews/page={p}/id={i}"
       "/sortby=mostrecent/json")

FIELDS = ["app", "app_id", "category", "store_rating", "store_n",
          "review_id", "country", "rating", "version", "date", "title", "content"]


def _entries(body):
    try:
        feed = json.loads(body).get("feed", {})
    except ValueError:
        return None
    e = feed.get("entry")
    if e is None:
        return []
    if isinstance(e, dict):
        e = [e]
    return [x for x in e if "im:rating" in x]


def fetch_page(url):
    """Entries, or None meaning THROTTLED rather than empty.

    The distinction is the whole point. collect_sector.py pages with
    `if not ents: break`, which treats a throttled page as the end of the
    storefront and silently truncates the collection with no error. Here an
    exhausted retry chain returns None, the caller stops paging that storefront
    AND records it as unknown, and main() prints the count. A number that was
    cut short by a rate limit is then visible instead of looking like data.
    """
    for wait in BACKOFF + (None,):
        try:
            req = urllib.request.Request(url,
                                         headers={"User-Agent": "offdomain-study/1.0"})
            with urllib.request.urlopen(req, timeout=30,
                                        context=ssl.create_default_context()) as r:
                body = r.read().decode("utf-8")
            ents = _entries(body)
            if ents:
                return ents
            if ents == []:
                # A real end-of-reviews page and a throttled page look
                # identical here, so both go round the retry loop. Only an
                # exhausted chain is called throttled.
                pass
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
        except Exception:
            pass
        if wait is None:
            return None
        time.sleep(wait)
    return None


def main():
    rows, seen = [], set()
    throttled = 0
    for app_id, name, cat, srating, sn in BASKET:
        got = 0
        for c in COUNTRIES:
            for p in PAGES:
                ents = fetch_page(URL.format(c=c, p=p, i=app_id))
                if ents is None:
                    throttled += 1
                    print("     throttled: %s %s page %d gave up after %d tries"
                          % (name, c, p, len(BACKOFF) + 1))
                    break
                if not ents:
                    break
                for e in ents:
                    rid = e["id"]["label"]
                    if rid in seen:
                        continue
                    seen.add(rid)
                    rows.append({
                        "app": name, "app_id": app_id, "category": cat,
                        "store_rating": srating, "store_n": sn,
                        "review_id": rid, "country": c,
                        "rating": e["im:rating"]["label"],
                        "version": e.get("im:version", {}).get("label", ""),
                        "date": e["updated"]["label"][:10],
                        "title": " ".join(e["title"]["label"].split()),
                        "content": " ".join(e["content"]["label"].split()),
                    })
                    got += 1
                time.sleep(GAP)
        print("  %-12s %-18s %4d written reviews  (store: %.2f from %s)"
              % (name, cat, got, srating, format(sn, ",")))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in sorted(rows, key=lambda x: (x["app"], x["date"])):
            w.writerow(r)
    print("\n  %d reviews across %d apps -> %s"
          % (len(rows), len(BASKET), os.path.relpath(OUT, HERE)))
    if throttled:
        print("  %d storefront page(s) were abandoned to a rate limit. The rows"
              % throttled)
        print("  above are what the feed gave, not what the apps hold.")
    if not rows:
        sys.exit("BUILD STOPPED: no reviews collected")


if __name__ == "__main__":
    main()
