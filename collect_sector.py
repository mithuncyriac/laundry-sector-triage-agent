#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Dubai's convenience economy: written reviews across 17 time-saving service apps.

    python collect_sector.py

Standard library only, Apple's public customer-reviews feed, no API key, no vendor.

WHY A BASKET AND NOT ONE COMPANY

Studying one operator tells you nothing, because you have nothing to compare it
with. Every app in this basket sits between 4.33 and 4.89 stars on the App Store.
If one of them turns out to have a sour written-review stream, the only way to know
whether that is a company problem or a sector problem is to measure the others the
same way, with the same code, on the same day.

That is also what makes this publishable. A teardown of one named company is a
complaint. The same method across a sector is a benchmark, and the named company
becomes a data point rather than a target.

THE BASKET

Seventeen UAE consumer apps whose product is saved time: groceries and food
delivered, cleaning, laundry, car care. Selected by searching Apple's public app
index for UAE service terms and keeping everything with 50+ ratings. Not a random
sample and not exhaustive: it is what that search returned, which is recorded here
so anyone can redo it.

Store ratings are a tap. Written reviews cost effort. This collects the second kind.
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
OUT = os.path.join(HERE, "data", "sector_reviews.csv")

# (app id, short name, model, store rating and count as read on 25 Nov 2026)
#
# THE PEER SET IS DEFINED BY THE OPERATING MODEL, NOT BY "CONVENIENCE".
#
# Every app here does the same hard thing: it takes physical custody of a
# customer's possessions, removes them from the home, processes them at a
# facility, and brings them back. That is what makes laundry different from
# food delivery, and it is where the failure modes live - items lost, items
# damaged, items swapped, a price agreed before the goods were seen and
# changed after.
#
# Deliberately EXCLUDED, and why:
#   grocery, food and rides (noon, talabat, Careem, InstaShop, Carrefour)
#       nothing of the customer's leaves the home; no custody, no re-pricing
#   in-home services (Justlife, Urban Company, Snabbit)
#       the work happens at the customer's address; again no custody
#   marketplaces (ServiceMarket)
#       they broker the job rather than run the operation
#
# Found by searching Apple's public UAE app index for eight laundry and
# garment-care terms and keeping every pickup-and-return operator with 50+
# ratings. Not exhaustive; it is what that search returned, recorded so the
# selection can be redone and argued with.
# Every id below was resolved against Apple's lookup API on 25 Nov 2026, not
# typed from memory: three of them were initially wrong when guessed.
BASKET = [
    (1037965236, "Washmen",           "pickup + return", 4.65, 5440),
    (1228254189, "justclean",         "pickup + return", 4.36, 4982),
    (1037581290, "Laundryheap",       "pickup + return", 4.30, 1220),
    (1274441896, "Laundry Box",       "pickup + return", 4.56, 621),
    (891211701,  "Champion Cleaners", "pickup + return", 4.38, 298),
    (1534014889, "WashOn",            "pickup + return", 4.67, 195),
    (1435726260, "5asec",             "pickup + return", 4.33, 80),
    (1577427402, "Bubble Care",       "pickup + return", 4.41, 70),
]

# UAE first, then the home stores most common among Dubai residents.
COUNTRIES = ["ae", "us", "gb", "in", "sa"]
PAGES = range(1, 11)                    # Apple's hard cap: 10 pages x 50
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


def fetch_page(url, tries=4):
    """Apple intermittently answers 200 with an EMPTY feed. Believing that once
    cost this project an entire country store, so an empty feed is retried."""
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sector-study/1.0"})
            with urllib.request.urlopen(req, timeout=30,
                                        context=ssl.create_default_context()) as r:
                last = r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
            time.sleep(2.0 * (attempt + 1))
            continue
        except Exception:
            time.sleep(2.0 * (attempt + 1))
            continue
        ents = _entries(last)
        if ents:
            return ents
        time.sleep(2.0 * (attempt + 1))
    return []


def main():
    rows, seen = [], set()
    for app_id, name, cat, srating, sn in BASKET:
        got = 0
        for c in COUNTRIES:
            for p in PAGES:
                ents = fetch_page(URL.format(c=c, p=p, i=app_id))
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
                time.sleep(0.35)
        print("  %-18s %4d written reviews  (store: %.2f from %s ratings)"
              % (name, got, srating, format(sn, ",")))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in sorted(rows, key=lambda x: (x["app"], x["date"])):
            w.writerow(r)
    print("\n  %d reviews across %d apps -> %s"
          % (len(rows), len(BASKET), os.path.relpath(OUT, HERE)))
    if not rows:
        sys.exit("BUILD STOPPED: no reviews collected")


if __name__ == "__main__":
    main()
