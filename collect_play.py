#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Collect Washmen & The Finery Google Play reviews.

    pip install google-play-scraper
    python collect_play.py

Uses the open-source google-play-scraper client against Play's own public review
endpoint. No API key and no paid vendor, so the pipeline is reproducible by anyone.

Play gives two things the Apple feed does not:
    replyContent / repliedAt  -> whether support answered, and how fast
    appVersion                -> which build the complaint was written against

Writes:
    data/play_reviews.csv

Same honest limits as the Apple side: reviewers are not a sample of customers, there
is no order id, no city and no service line, and Washmen and The Finery share one
listing so the two businesses cannot be split apart except where a reviewer names one.
"""

import csv
import os
import sys
import time

APP_ID = "com.getwashmen.app"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "play_reviews.csv")

# Play filters reviews by store language. Dubai writes in both.
LANGS = ["en", "ar"]
COUNTRY = "ae"
BATCH = 200
MAX_PER_LANG = 3000

FIELDS = ["review_id", "lang", "score", "date", "version", "content",
          "thumbs_up", "reply_text", "reply_date"]


def main():
    try:
        from google_play_scraper import Sort, reviews
    except ImportError:
        sys.exit("BUILD STOPPED: pip install google-play-scraper")

    rows, seen = [], set()

    for lang in LANGS:
        token, got = None, 0
        while got < MAX_PER_LANG:
            try:
                batch, token = reviews(APP_ID, lang=lang, country=COUNTRY,
                                       sort=Sort.NEWEST, count=BATCH,
                                       continuation_token=token)
            except Exception as exc:
                print("  %s stopped: %s" % (lang, exc))
                break
            if not batch:
                break
            for r in batch:
                rid = r.get("reviewId")
                if not rid or rid in seen:
                    continue
                seen.add(rid)
                at = r.get("at")
                rep = r.get("repliedAt")
                rows.append({
                    "review_id": rid,
                    "lang": lang,
                    "score": r.get("score", ""),
                    "date": at.isoformat() if at else "",
                    # reviewCreatedVersion is the build the user was on; appVersion is
                    # the listing's current build, so prefer the former.
                    "version": r.get("reviewCreatedVersion") or "",
                    "content": (r.get("content") or "").replace("\n", " ").strip(),
                    "thumbs_up": r.get("thumbsUpCount", 0),
                    "reply_text": (r.get("replyContent") or "").replace("\n", " ").strip(),
                    "reply_date": rep.isoformat() if rep else "",
                })
                got += 1
            if token is None:
                break
            time.sleep(0.5)
        print("  %-3s %4d reviews" % (lang, got))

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
