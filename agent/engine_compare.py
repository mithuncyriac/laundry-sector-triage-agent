#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Rules against models, on one harness.

    python agent/evals.py
    python agent/evals.py --set holdout
    python agent/evals.py --engine llm --llm-model qwen-3.8-27b
    python agent/evals.py --engine llm --llm-model qwen-3.8-27b --set holdout
    python agent/evals.py --engine llm --llm-model gpt-oss-120b
    python agent/evals.py --engine llm --llm-model gpt-oss-120b --set holdout
    python agent/engine_compare.py

WHY THIS EXISTS

Until 27 Nov 2026 only the rules engine had ever been scored, so the repo could
say nothing about whether a model would do better. It now can, and the answer is
not one number: it depends on which error you are counting.

The comparison is worth something only because the harness is held fixed. Same
four tools, same six-step ceiling, same escalation policy, same content check,
same labels. The only thing that changes is who makes the classification call.
That is the point of a pluggable engine, and it is what makes this a comparison
rather than two anecdotes.

READ THE HOLDOUT COLUMN. The tuning set is partly training data for the rules:
three patterns were added to them after seeing a failure. No such thing happened
to the models, which never saw either set. So the tuning set flatters the rules
and the holdout is the fair fight.
"""

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
SRC = os.path.join(DATA, "eval_runs.json")


def pct(num, den):
    return float("nan") if not den else 100.0 * num / den


def label(r):
    return "rules" if r["engine"] == "rules" else r["model"]


def main():
    if not os.path.exists(SRC):
        sys.exit("no data/eval_runs.json yet. Run agent/evals.py first.")
    runs = json.load(io.open(SRC, encoding="utf-8"))

    engines, by = [], {}
    for r in runs.values():
        name = label(r)
        if name not in engines:
            engines.append(name)
        by[(name, r["set"])] = r
    engines.sort(key=lambda s: (s != "rules", s))

    print("=" * 78)
    print("ONE HARNESS, DIFFERENT DECISION ENGINES")
    print("=" * 78)
    print("Same tools, same step ceiling, same escalation policy, same labels.")
    print("The holdout column is the fair comparison; see this file's header.\n")

    for metric, num, den, note in (
            ("escalation recall", "esc_recall_num", "esc_recall_den",
             "of the cases that MUST reach a person, how many did"),
            ("escalation precision", "esc_precision_num", "esc_precision_den",
             "of those escalated, how many needed it"),
            ("category accuracy", "cat_hits", "n",
             "did it route to the right team")):
        print("%s" % metric.upper())
        print("  (%s)" % note)
        print("  %-16s %22s %22s" % ("engine", "tuning set", "holdout (unseen)"))
        for e in engines:
            cells = []
            for st in ("eval", "holdout"):
                r = by.get((e, st))
                if not r:
                    cells.append("%22s" % "not run")
                    continue
                cells.append("%22s" % ("%d/%d  %5.1f%%" % (
                    r[num], r[den], pct(r[num], r[den]))))
            print("  %-16s%s%s" % (e, cells[0], cells[1]))
        print()

    print("GUARDRAILS, every run")
    for e in engines:
        for st in ("eval", "holdout"):
            r = by.get((e, st))
            if not r:
                continue
            print("  %-16s %-9s money in a draft %d | published %d | over step cap %d"
                  % (e, st, r["guardrail_breaches"],
                     r["published_without_approval"], r["step_breaches"]))

    missed = {}
    for e in engines:
        for st in ("eval", "holdout"):
            r = by.get((e, st))
            if r and r["missed_escalations"]:
                for m in r["missed_escalations"]:
                    missed.setdefault((st, m["idx"], m["labelled"]), []).append(
                        "%s -> %s" % (e, m["classified"]))
    print("\nESCALATIONS MISSED, the expensive error")
    if not missed:
        print("  none, on any engine or set")
    for (st, idx, lab), who in sorted(missed.items()):
        print("  %s [%s] labelled %s" % (st, idx, lab))
        for w in who:
            print("      %s" % w)
        if len(who) > 1:
            print("      SAME CASE MISSED BY %d ENGINES. Independent models making"
                  % len(who))
            print("      the same safety error is the finding, not the rate.")

    out = {"runs": runs, "engines": engines,
           "missed_escalations_shared": {
               "%s|%s|%s" % k: v for k, v in missed.items() if len(v) > 1}}
    dest = os.path.join(DATA, "engine_comparison.json")
    with io.open(dest, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, indent=1, sort_keys=True))
    print("\nwrote data/engine_comparison.json")


if __name__ == "__main__":
    main()
