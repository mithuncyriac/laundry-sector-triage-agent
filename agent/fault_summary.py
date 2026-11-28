#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pool the three fault schedules into one table.

    python agent/fault_injection.py --json                # writes schedule A
    python agent/fault_injection.py --schedule B --json
    python agent/fault_injection.py --schedule C --json
    python agent/fault_summary.py

WHY THIS EXISTS

Each schedule is a different seeded draw of which tool fails on which call. One
schedule is one sample. Quoting a single schedule's percentage invites the only
question that matters about it: out of how many, and would another draw agree?

This reads the three result files and reports the same quantity three times, so
the spread is visible instead of hidden. It computes nothing new; it only adds up
what fault_injection.py already wrote, which is the point. No figure in the
write-up should be typed by hand from a console.

Schedule A was visible while the tripwire was written. B and C were frozen first,
so the "unseen" column is the honest one.
"""

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
SCHEDULES = ("A", "B", "C")
UNSEEN = ("B", "C")


TAG = ""          # set from --model


def load(s):
    name = ("fault_findings%s.json" % TAG if s == "A"
            else "fault_findings%s_%s.json" % (TAG, s))
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        sys.exit("missing %s\nrun: python agent/fault_injection.py --schedule %s --json"
                 % (name, s))
    d = json.load(io.open(p, encoding="utf-8"))
    if d["schedule"] != s:
        sys.exit("%s holds schedule %s, not %s. Rerun it." % (name, d["schedule"], s))
    return d


def pct(k, n):
    return float("nan") if not n else 100.0 * k / n


def main():
    global TAG
    model = None
    for a in sys.argv[1:]:
        if a.startswith("--model="):
            model = a.split("=", 1)[1]
            TAG = "_" + model.replace(".", "_")
    runs = {s: load(s) for s in SCHEDULES}
    seen = {s: runs[s]["by_type"] for s in SCHEDULES}

    print("=" * 74)
    print("FAULT INJECTION, POOLED OVER %d SEEDED SCHEDULES" % len(SCHEDULES))
    print("engine: %s" % (model or "rules"))
    print("=" * 74)
    print("%d reviews per schedule, %g%% fault rate, tripwire on."
          % (runs["A"]["n"], 100 * runs["A"]["rate"]))
    print("Each review runs clean, then faulted, and is compared with itself.\n")

    print("  %-9s %-10s %7s %8s %8s %8s" %
          ("fault", "schedule", "live", "crashed", "silent", "rate"))
    print("  " + "-" * 56)
    totals = {}
    for t in ("latency", "error", "wrong"):
        tl = tc = ts = 0
        for s in SCHEDULES:
            r = seen[s][t]
            tl += r["live"]; tc += r["crashed"]; ts += r["silent"]
            print("  %-9s %-10s %7d %8d %8d %7.1f%%" %
                  (t, s + (" (seen)" if s == "A" else ""), r["live"],
                   r["crashed"], r["silent"], r["silent_rate"]))
        totals[t] = {"live": tl, "crashed": tc, "silent": ts, "rate": pct(ts, tl)}
        print("  %-9s %-10s %7d %8d %8d %7s" %
              ("", "ALL THREE", tl, tc, ts,
               "-" if not tl else "%.1f%%" % pct(ts, tl)))
        print("  " + "-" * 56)

    print("\nTHE EXPENSIVE FAILURE: a case that was going to a human, and now is not")
    print("  %-10s %12s %12s %12s" % ("schedule", "no check", "tripwire", "false alarms"))
    off_t = on_t = fa_t = 0
    off_u = on_u = 0
    for s in SCHEDULES:
        off = runs[s]["tripwire_off"]["esc_lost"]
        on = runs[s]["tripwire_on"]["esc_lost"]
        fa = runs[s]["tripwire_on"]["false_alarms"]
        off_t += off; on_t += on; fa_t += fa
        if s in UNSEEN:
            off_u += off; on_u += on
        print("  %-10s %12d %12d %12d" % (s + (" (seen)" if s == "A" else ""), off, on, fa))
    print("  %-10s %12d %12d %12d" % ("ALL THREE", off_t, on_t, fa_t))
    print("  %-10s %12d %12d" % ("UNSEEN B+C", off_u, on_u))
    print("\n  %d such cases occurred in total. The tripwire caught %d of them,"
          % (off_t, off_t - on_t))
    print("  with %d false alarms. On the two schedules frozen before it was"% fa_t)
    print("  written: %d case%s, %d still reaching nobody."
          % (off_u, "" if off_u == 1 else "s", on_u))
    print("  n=%d. That is an argument for the check being cheap, not for it working."
          % off_t)

    out = {
        "schedules": list(SCHEDULES),
        "unseen_schedules": list(UNSEEN),
        "reviews_per_schedule": runs["A"]["n"],
        "fault_rate": runs["A"]["rate"],
        "engine": model or "rules",
        "by_fault_pooled": totals,
        "by_fault_per_schedule": {t: {s: seen[s][t] for s in SCHEDULES}
                                  for t in ("latency", "error", "wrong")},
        "esc_lost": {
            "per_schedule": {s: {"no_check": runs[s]["tripwire_off"]["esc_lost"],
                                 "tripwire": runs[s]["tripwire_on"]["esc_lost"],
                                 "false_alarms": runs[s]["tripwire_on"]["false_alarms"]}
                             for s in SCHEDULES},
            "total_no_check": off_t, "total_tripwire": on_t,
            "total_false_alarms": fa_t,
            "unseen_no_check": off_u, "unseen_tripwire": on_u},
        "overall_silent_rate_per_schedule": {
            s: {"no_check": runs[s]["tripwire_off"]["silent_rate"],
                "tripwire": runs[s]["tripwire_on"]["silent_rate"]} for s in SCHEDULES},
    }
    dest = os.path.join(DATA, "fault_summary%s.json" % TAG)
    with io.open(dest, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, indent=1, sort_keys=True))
    print("\nwrote data/fault_summary%s.json" % TAG)


if __name__ == "__main__":
    main()
