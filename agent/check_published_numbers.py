#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Does the published article still say what the result files say?

    python agent/check_published_numbers.py
    python agent/check_published_numbers.py path/to/article.txt

WHY

The fault-injection piece ends with the sentence "No number here was typed from
a console." That is a claim about process and it was true when written, which is
not the same as being true now. Numbers go stale in one direction only: the data
is rerun, the prose is not, and the article keeps asserting a figure nobody can
reproduce. This project has already had that failure twice, once when a chart
read a file a later run had replaced and once when the headline rate was pooled
over three schedules while the engine table beside it used ten.

So the claim is a test. Every figure below is computed from data/ and then
searched for in the published text. A number that is in the data and not in the
article is fine, because an article selects. A number that is in the article and
no longer in the data is the failure this catches.

WHAT IT CANNOT DO

It checks the figures listed in CLAIMS and nothing else, so adding a number to
the article without adding it here leaves that number unchecked. It matches
strings, so it cannot tell "68.6%" describing the pooled rate from "68.6%"
describing something else. It is a staleness alarm, not a proof of correctness.
"""

import glob
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DEFAULT = os.path.join(os.path.dirname(ROOT), "green-talk-publication",
                       "publish", "s03-fault-injection-medium.txt")
SETS = ("eval", "holdout", "sector")


def load():
    rows = {}
    for f in sorted(glob.glob(os.path.join(DATA, "fault_summary*.json"))):
        d = json.load(io.open(f, encoding="utf-8"))
        rows[(d.get("engine", "rules"), d.get("set") or "eval")] = d
    pt_path = os.path.join(DATA, "engine_paired_test.json")
    pt = (json.load(io.open(pt_path, encoding="utf-8"))
          if os.path.exists(pt_path) else None)
    return rows, pt


def claims(rows, pt):
    """(label, the string the article must contain) computed from data/."""
    out = []
    live = silent = crashed = latency = esc = esc_tw = 0
    for s in SETS:
        d = rows.get(("rules", s))
        if not d:
            sys.exit("missing the rules summary for set %r. Run: "
                     "python agent/fault_summary.py --set=%s" % (s, s))
        w = d["by_fault_pooled"]["wrong"]
        live += w["live"]; silent += w["silent"]; crashed += w["crashed"]
        latency += d["by_fault_pooled"]["latency"]["live"]
        esc += d["esc_lost"]["total_no_check"]
        esc_tw += d["esc_lost"]["total_tripwire"]
        out.append(("%s silent rate" % s, "%.1f%%" % w["rate"]))
        out.append(("%s reviews" % s, "%d reviews" % d["reviews_per_schedule"]))

    out.append(("latency runs", "{:,} runs".format(latency)))
    out.append(("crashes", "{:,} of {:,}".format(crashed + live, latency)))
    out.append(("silent of completed", "{:,} of {:,}".format(silent, live)))
    out.append(("pooled rate", "%.1f%%" % (100.0 * silent / live)))
    out.append(("escalations lost", "%d of the" % esc))
    out.append(("escalations caught", "caught %d" % (esc - esc_tw)))

    if pt:
        r = pt["rules_minus_models"]
        words = {20: "twenty", 30: "thirty", 40: "forty"}
        n = words.get(r["of"], str(r["of"]))
        out.append(("paired win count",
                    "%s cells out of %s" % (n, n)))
        out.append(("paired mean gap", "%.1f points" % r["mean"]))
        out.append(("paired t", "t(%d) = %.2f" % (r["df"], r["t"])))
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    if not os.path.exists(path):
        sys.exit("no article at %s\nBuild it with "
                 "green-talk-publication/make_paste_copy.py" % path)
    art = io.open(path, encoding="utf-8").read().lower()
    rows, pt = load()
    cs = claims(rows, pt)

    print("=" * 66)
    print("PUBLISHED NUMBERS AGAINST data/")
    print("=" * 66)
    print("%s\n" % os.path.relpath(path, os.path.dirname(ROOT)))
    missing = 0
    for label, needle in cs:
        ok = needle.lower() in art
        missing += 0 if ok else 1
        print("  %-22s %-22s %s" % (label, needle, "ok" if ok else "NOT IN TEXT"))
    print("\n%d of %d figures from data/ are in the article." % (len(cs) - missing,
                                                                 len(cs)))
    if missing:
        print("A figure missing here is only a problem if the article still")
        print("quotes the OLD value. Read the ones marked and decide.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
