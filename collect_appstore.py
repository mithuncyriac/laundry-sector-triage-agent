#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Collect Washmen & The Finery App Store reviews from Apple's PUBLIC customer-reviews
RSS feed. Standard library only, no API key, no vendor, no account.

    python collect_appstore.py

Apple caps the feed at 10 pages x 50 reviews per country store, and a review only
appears in the store of the reviewer's Apple account country. Dubai is an expatriate
city, so UAE residents review from many home stores; we sweep a spread of them and
de-duplicate on review id.

Writes:
    data/appstore_raw/<country>_p<page>.json   every raw response, unedited
    data/appstore_reviews.csv                  one de-duplicated row per review

Honest limits, carried into the analysis:
  - This is a sample of reviewers, not of customers. People who review skew to the
    delighted and the furious.
  - Apple's feed gives no order id, no service line and no city, so a review cannot be
    tied to a facility or a route.
  - "The Finery" and "Washmen" share one app and one listing, so the two businesses
    cannot be separated except where a reviewer names one.
"""

import csv
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

APP_ID = "1037965236"          # Washmen & The Finery
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "appstore_raw")
OUT = os.path.join(HERE, "data", "appstore_reviews.csv")

# UAE first, then the home stores most common among Dubai residents.
COUNTRIES = ["ae", "us", "gb", "in", "sa", "eg", "pk", "ph", "lb", "jo", "za", "au", "ca", "de", "fr"]
PAGES = range(1, 11)           # Apple's hard cap
URL = ("https://itunes.apple.com/{c}/rss/customerreviews/page={p}/id=" + APP_ID
       + "/sortby=mostrecent/json")

FIELDS = ["review_id", "country", "rating", "version", "date", "title", "content",
          "vote_sum", "vote_count"]


def _get(url):
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "review-collector/1.0"})
    with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
        return r.read().decode("utf-8")


def _entries(body):
    """Reviews in a feed body, or None if the body is not a usable feed."""
    try:
        feed = json.loads(body).get("feed", {})
    except ValueError:
        return None
    entries = feed.get("entry")
    if entries is None:
        return []
    if isinstance(entries, dict):                # Apple collapses a 1-entry page
        entries = [entries]
    # The first entry on page 1 is the app itself, not a review.
    return [e for e in entries if "im:rating" in e]


def fetch_page(url, tries=4):
    """Return (body, entries).

    Apple's feed intermittently answers HTTP 200 with a valid but EMPTY feed, even
    for a store that has reviews. Treating that as "no more pages" silently drops a
    whole country: the first run of this script lost the entire UAE store that way.
    So an empty feed is retried, and only a repeated empty is believed.
    """
    last_body = None
    for attempt in range(tries):
        try:
            body = _get(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, []                  # no such page for this store
            if attempt == tries - 1:
                raise
            time.sleep(2.0 * (attempt + 1))
            continue
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(2.0 * (attempt + 1))
            continue

        last_body = body
        ents = _entries(body)
        if ents:
            return body, ents
        time.sleep(2.0 * (attempt + 1))          # empty feed: back off and retry
    return last_body, []


def main():
    os.makedirs(RAW, exist_ok=True)
    rows, seen, per_country = [], set(), {}

    for c in COUNTRIES:
        got = 0
        for p in PAGES:
            body, entries = fetch_page(URL.format(c=c, p=p))
            if body:
                path = os.path.join(RAW, "%s_p%d.json" % (c, p))
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(body)
            if not entries:
                break
            for e in entries:
                rid = e["id"]["label"]
                if rid in seen:
                    continue
                seen.add(rid)
                rows.append({
                    "review_id": rid,
                    "country": c,
                    "rating": e["im:rating"]["label"],
                    "version": e.get("im:version", {}).get("label", ""),
                    "date": e["updated"]["label"],
                    "title": e["title"]["label"].replace("\n", " ").strip(),
                    "content": e["content"]["label"].replace("\n", " ").strip(),
                    "vote_sum": e.get("im:voteSum", {}).get("label", "0"),
                    "vote_count": e.get("im:voteCount", {}).get("label", "0"),
                })
                got += 1
            time.sleep(0.4)                      # be polite to Apple
        per_country[c] = got
        print("  %-3s %4d new reviews" % (c, got))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in sorted(rows, key=lambda x: x["date"]):
            w.writerow(r)

    print("\n  %d unique reviews -> %s" % (len(rows), os.path.relpath(OUT, HERE)))
    if not rows:
        sys.exit("BUILD STOPPED: no reviews collected")


if __name__ == "__main__":
    main()
