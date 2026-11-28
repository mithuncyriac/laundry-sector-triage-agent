#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Build the labelled evaluation set for the triage harness.

    python agent/build_eval_set.py      -> agent/eval_set.csv

WHY THIS FILE EXISTS, AND WHY IT IS THE HONEST PART OF THE PROJECT

The triage agent classifies reviews with keyword rules. If I then scored it against
labels produced by those same keyword rules, the score would be 100% by construction
and would mean nothing. So the labels here were produced by READING all 60 reviews
and deciding each one by hand, before the rules were written.

That makes the score real, and it also makes it provisional: these are ONE coder's
labels. Standard practice is a second independent coder and an agreement statistic
(Krippendorff's alpha) before any score is quoted outside. That has not been done.
Until it has, treat every number the eval prints as indicative, not established.

The 60 reviews are every 1-2 star review with more than 50 characters of text posted
from 2024 onwards, across both app stores, sorted by date. The selection rule is in
`select()` below, so the same 60 rebuild from the raw CSVs every time.

TAXONOMY. Derived from reading the reviews, not from a generic complaint dictionary.
The split that matters is price_vs_quote against price_level: "you charged me more
than the app said" is a process defect with an owner and a fix, while "you are
expensive" is a positioning question for someone else entirely. A generic dictionary
merges them and loses the finding.
"""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "eval_set.csv")

# (index, primary label, must_escalate, why this label, fingerprint)
# The fingerprint is a distinctive fragment of the review the label was written
# for. The build FAILS if it is not present at that index. This exists because a
# sort tie-break once silently swapped two rows, putting a label on the wrong
# review and corrupting the score without any error.
LABELS = [
    (0,  "late_or_noshow",       0, "delivery a day or more past the stated time", "a day or more later"),
    (1,  "price_vs_quote",       1, "gave 1 suit + 1 jacket, billed as 2 suits + pants", "gave 1 suit and 1 jacket"),
    (2,  "lost_item",            1, "kandora lost, then told he never submitted it", "kendora"),
    (3,  "clean_quality",        0, "clothes returned smelling bad", "my clothes stink"),
    (4,  "price_vs_quote",       1, "2 prayer mats billed as full rugs, kids' as adult", "prayer mats"),
    (5,  "late_or_noshow",       0, "held 2 days, returned unwashed at midnight", "send them back to you unwashed"),
    (6,  "damaged_item",         1, "leather damaged in wash, asked to pay for the repair", "booked a shoe cleaning"),
    (7,  "price_level",          0, "AED 200 for 2 suits and trousers, no defect alleged", "for 2 suits and 1 trousers"),
    (8,  "price_vs_quote",       1, "AED 55 quote became AED 460", "55 aed transformed"),
    (9,  "late_or_noshow",       0, "driver late both times", "driver was late both times"),
    (10, "price_level",          0, "AED 75-100 shoe wash judged too expensive", "75-100aed for shoe wash"),
    (11, "price_vs_quote",       1, "quoted one price, charged another; agent unsure", "simple cotton dress"),
    (12, "damaged_item",         1, "expensive shoes ruined, no proactive resolution", "absolutely ruined very expensive shoes"),
    (13, "compensation_dispute", 1, "shoes not returned, bags mixed, AED 75 declined", "they got everything wrong"),
    (14, "late_or_noshow",       0, "never delivered on the promised day, twice", "always late in delivering"),
    (15, "clean_quality",        0, "ironing imprecise against the price paid", "no precision in the ironing"),
    (16, "clean_quality",        0, "long-term customer, decline evidenced with images", "going down the drain"),
    (17, "lost_item",            1, "t-shirt lost on the first order", "lost one of my t-shirts"),
    (18, "app_or_tech",          0, "app not automated, always needs a person", "not really automated"),
    (19, "marketing_spam",       1, "WhatsApp ads continued after repeated opt-out", "spamming my whatsapp"),
    (20, "damaged_item",         1, "sweater returned with ink stains and faded colour", "ink stains and faded color"),
    (21, "price_vs_quote",       1, "extra service charge taken", "make fool and take extra service charge"),
    (22, "late_or_noshow",       0, "pickup late an hour with no message, marked failed", "the pickup is rude"),
    (23, "late_or_noshow",       0, "11pm instead of 11am, repeated on the second order", "11 pm instead of 11am"),
    (24, "damaged_item",         1, "clothes damaged by sewn-in QR tags", "qr codes they sew"),
    (25, "price_vs_quote",       1, "card charged before the repair was agreed, then more", "ordered shoe repair"),
    (26, "price_level",          0, "pushed to pricier services, plain cleaning refused", "loot for money"),
    (27, "clean_quality",        1, "alleges before/after photos faked with lighting", "faking before and after photos"),
    (28, "rating_text_mismatch", 1, "1 star but the text is entirely positive", "fantastic service and great quality app"),
    (29, "clean_quality",        0, "no quality control, garments lose shape and fade", "no quality control"),
    (30, "delivery_handling",    0, "order hung on the door, items fell on the floor", "hanging on my apartment door"),
    (31, "marketing_spam",       1, "cold call after registering, called harassment", "this is harassment"),
    (32, "price_level",          0, "compared prices before ordering, found them high", "i got shocked cause it"),
    (33, "price_vs_quote",       1, "voucher failed, no fee detail, AED 93 charged", "free voucher through adidas"),
    (34, "compensation_dispute", 1, "damage acknowledged, response dismissive", "aloof and dismissive one liner"),
    (35, "compensation_dispute", 1, "new trainers ruined, no feedback and no refund", "ruined by brand new samba"),
    (36, "compensation_dispute", 1, "refund promised three times, no proof of transfer", "no proof of transfer"),
    (37, "app_or_tech",          0, "card payments fail in the app", "card payments dont work"),
    (38, "price_vs_quote",       1, "card debited above the agreed amount", "they take more than what you agreed"),
    (39, "compensation_dispute", 1, "bag worth AED 12k, AED 500 offered", "worth more than 12 k"),
    (40, "late_or_noshow",       1, "alleges staff lied about pickup timings", "incompetency of everyone"),
    (41, "wrong_address",        1, "AED 1,000 shoes to a wrong address, then lost", "2 brand new pair of shoes worth 1000 aed"),
    (42, "damaged_item",         1, "canvas shoes returned more discoloured", "white canvas shoes"),
    (43, "price_level",          0, "judged overpriced, no defect alleged", "waaaaay overpriced"),
    (44, "damaged_item",         1, "lace torn, repair left threads sticking out", "accidentally torn the lace"),
    (45, "price_vs_quote",       1, "bag signage ignored, billed 3x, turnaround slipped", "just a front end"),
    (46, "wrong_address",        1, "delivered to another address, second occurrence", "delivered to another address"),
    (47, "price_level",          0, "triple market price, stains remained", "paid triple the market price"),
    (48, "late_or_noshow",       1, "app says 1-2 days, actual 5-7; alleges lying", "at least it needs 5-7 days"),
    (49, "price_vs_quote",       1, "overcharging", "irrational pricing"),
    (50, "app_or_tech",          0, "reinstall needed on the last four orders", "had to uninstall and reinstall"),
    (51, "price_vs_quote",       1, "irrelevant amounts deducted by the payment system", "bedding only"),
    (52, "app_or_tech",          0, "app never loads, staff must send a link", "it never loads"),
    (53, "service_general",      1, "names The Finery, service called chaotic", "the finery"),
    (54, "clean_quality",        0, "bags returned dirty, wet and smelling", "dirty, wet, with a stinky"),
    (55, "price_level",          0, "expensive for the service provided", "expensive for the service provided"),
    (56, "clean_quality",        0, "garments shiny, smell bad, turnaround long", "better companies available"),
    (57, "late_or_noshow",       0, "late pickup and late drop-off", "late and expensive"),
    (58, "clean_quality",        0, "returned dirty, detergent smells bad", "detergent smell terrible"),
    (59, "item_mixup",           1, "wrong bedsheets returned, second occurrence", "wrong bedsheets"),
]


def select(lo="2024", hi="9999"):
    """Every 1-2 star review with >50 chars of text in [lo, hi], both stores, by date.

    Deterministic: the same rows rebuild from the raw CSVs every run.
    """
    rows = []
    for name, src in (("appstore_reviews.csv", "ios"), ("play_reviews.csv", "android")):
        path = os.path.join(ROOT, "data", name)
        if not os.path.exists(path):
            sys.exit("BUILD STOPPED: missing %s. Run collect_appstore.py and "
                     "collect_play.py first." % path)
        with open(path, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                rating = int(r.get("rating") or r.get("score"))
                title = (r.get("title") or "").strip()
                body = (r.get("content") or "").strip()
                text = " ".join((((title + ". ") if title else "") + body).split())
                if rating <= 2 and len(text) > 50 and lo <= r["date"][:4] <= hi:
                    rows.append({"date": r["date"][:10], "source": src,
                                 "rating": rating, "text": text})
    rows.sort(key=lambda x: (x["date"], x["source"], x["rating"], x["text"]))
    return rows


# ---------------------------------------------------------------------------
# HOLDOUT: 2022-2023.
#
# The classifier rules were written and tuned against the 2024+ set above, and
# never saw these. Scoring on them is therefore a genuine generalisation test and
# the only unbiased figure in the repo.
#
# The same coder labelled both sets, so same-coder bias is NOT removed by this.
# Only the tuning bias is.
# ---------------------------------------------------------------------------
HOLDOUT = [
    (0,  "clean_quality",        0, "wrinkles, creases not followed, repress needed", "wrinkles on shirts"),
    (1,  "price_level",          0, "overpriced, no billing defect alleged", "7 dirhams to press one t shirt"),
    (2,  "wrong_address",        1, "dry cleaning delivered to a wrong address", "delivering to a wrong address"),
    (3,  "price_level",          0, "prices judged extremely expensive", "extremely expensive"),
    (4,  "support_unresponsive", 1, "zero customer service", "zero customer service"),
    (5,  "support_unresponsive", 1, "good service undone by support", "their customer service ruined it"),
    (6,  "price_vs_quote",       1, "bill shows AED 65, charged AED 606", "bill shows 65 aed"),
    (7,  "support_unresponsive", 1, "special requests ignored, worst support", "don't adhere to any special request"),
    (8,  "price_vs_quote",       1, "app price 31, paid 47, hidden fees", "in the app the price is 31dhs"),
    (9,  "app_or_tech",          0, "forced app updates every few weeks", "too many app updates"),
    (10, "app_or_tech",          0, "cannot open the app, stuck on update", "impossible to open the app"),
    (11, "service_general",      1, "never ordered; a review of other reviews", "dodged the bullet"),
    (12, "app_or_tech",          0, "update loop, reinstall did not help", "takes me to google play but there is no update"),
    (13, "app_or_tech",          0, "reinstall needed for every order", "uninstall and reinstall for every order"),
    (14, "compensation_dispute", 1, "clothes ruined and compensation refused", "don't even compensate"),
    (15, "late_or_noshow",       0, "not delivered on time, phone unanswered", "did not deliver on time"),
    (16, "damaged_item",         1, "high-end pieces repeatedly ruined", "ruining all my high end pieces"),
    (17, "late_or_noshow",       0, "order not collected, then cancelled", "collect and just cancel"),
    (18, "clean_quality",        0, "clothes returned smelling bad", "my clothes smell bad"),
    (19, "lost_item",            1, "clothes lost and ruined, complaint mocked", "mocked me over email"),
    (20, "app_or_tech",          0, "blank page after address confirmation", "it goes to a blank page"),
    (21, "price_level",          0, "suit jacket up from AED 33 to 42", "price hike"),
    (22, "price_level",          0, "cheaper alternatives nearby", "worst pricing experience"),
    (23, "item_mixup",           1, "another person's clothes sent; abayas billed as jalabiyas", "another persons clothes"),
    (24, "service_general",      1, "coverage limited to major cities", "they only cover major cities"),
    (25, "damaged_item",         1, "shoes destroyed, complaint contested", "they destroyed my shoes"),
    (26, "lost_item",            1, "laundry bag lost, AED 3,000 of clothes", "lost my laundry bag"),
    (27, "clean_quality",        0, "trousers pressed wrongly twice, charged again", "pressed like jeans"),
    (28, "late_or_noshow",       0, "never on time, chat support does not reply", "never on time"),
    (29, "price_level",          0, "prices more than four times the market", "more than 4 times"),
    (30, "service_general",      1, "location not covered, could not order", "don't support my location"),
    (31, "lost_item",            1, "only one of two bags returned", "received only home care bag"),
    (32, "price_level",          0, "AED 75 for one garment judged unfair", "disappointed and overpriced"),
]


def emit(labels, rows, out, name):
    if len(rows) != len(labels):
        sys.exit("BUILD STOPPED: %s selection returned %d reviews but there are %d "
                 "labels. The raw data changed; re-read and re-label before trusting "
                 "any score." % (name, len(rows), len(labels)))

    bad = [(i, fp, r["text"][:70]) for (i, _, _, _, fp), r in zip(labels, rows)
           if fp not in r["text"].lower()]
    if bad:
        print("BUILD STOPPED: %s label/review misalignment at %d index(es)."
              % (name, len(bad)))
        for i, fp, txt in bad[:8]:
            print("  idx %-3d expected a review containing %r" % (i, fp))
            print("          got: %s..." % txt)
        sys.exit(1)

    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["idx", "date", "source", "rating", "label", "must_escalate",
                    "label_reason", "text"])
        for (i, label, esc, why, fp), r in zip(labels, rows):
            w.writerow([i, r["date"], r["source"], r["rating"], label, esc, why, r["text"]])

    esc = sum(l[2] for l in labels)
    print("  %-8s %2d reviews, %2d must escalate (%.0f%%)  -> %s"
          % (name, len(rows), esc, 100.0 * esc / len(labels), os.path.basename(out)))


def main():
    rows = select("2024", "9999")
    hold = select("2022", "2023")
    emit(LABELS, rows, OUT, "tuning")
    emit(HOLDOUT, hold, os.path.join(HERE, "holdout_set.csv"), "holdout")

    esc = sum(l[2] for l in LABELS)


if __name__ == "__main__":
    main()
