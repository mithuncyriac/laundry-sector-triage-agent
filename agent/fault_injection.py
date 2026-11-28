#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
What happens to this harness when its own tools lie to it?

    python agent/fault_injection.py              # the headline measurement
    python agent/fault_injection.py --schedule B # a fault schedule nothing was tuned on

THE QUESTION

Every agent system is a model plus a set of tools. The tools are assumed correct.
In production they are not: an API times out, a lookup returns last week's row, a
service answers 200 with the wrong body. The interesting failure is not the crash.
It is the case where a tool returns something PLAUSIBLE AND WRONG, the agent
believes it, and the system returns a confident answer that is silently incorrect.

THE METRIC: SILENT FAILURE RATE

    silent failure = an injected fault changed the routing decision
                     AND nothing in the system flagged it

A crash is cheap, you can see it. A silent failure is expensive, because it looks
exactly like a success. This measures the expensive one.

HOW FAULTS ARE INJECTED

A proxy sits between the loop and its tools (`_invoke` in triage_agent.py). Every
fault decision is seeded on (schedule, tool, call index, review index), so a run is
fully reproducible: same schedule, same faults, every time, on any machine.

Three fault types, the same three as the MCP proxy this is modelled on:
    latency   the tool is slow. Should change nothing. Included as a control: if
              latency moves the decision, something is wrong with the harness.
    error     the tool raises. Loud, and the easiest to handle.
    wrong     the tool returns a well-formed, plausible, incorrect value. This is
              the one that matters and the one most systems never test.

WHAT IS BEING COMPARED

Each review is run twice: once clean, once faulted. The clean run is ground truth
for that review, so this measures the harness against ITSELF and needs no labels.
That is deliberate: it means the number is not limited by the quality of my
labelling, and it is the one figure in this repo that no coder judgement touches.
"""

import argparse
import csv
import hashlib
import os
import re
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from triage_agent import (LLM, POLICY, configure_llm, run_triage,  # noqa: E402
                          save_llm_cache)

FAULT_TYPES = ("latency", "error", "wrong")
CATEGORIES = list(POLICY.keys())


class FaultInjector:
    """Seeded, reproducible faults in front of the tool layer."""

    def __init__(self, schedule="A", rate=0.30, review_idx=0, types=FAULT_TYPES):
        self.schedule = schedule
        self.rate = rate
        self.review_idx = review_idx
        self.types = types

    def _draw(self, tool, call_n):
        key = "%s|%s|%d|%d" % (self.schedule, tool, call_n, self.review_idx)
        h = hashlib.sha256(key.encode()).digest()
        fire = int.from_bytes(h[:8], "big") / float(1 << 64)
        pick = int.from_bytes(h[8:12], "big") % len(self.types)
        alt = int.from_bytes(h[12:16], "big")
        return fire, self.types[pick], alt

    def wrap(self, tool, call_n, fn, *args):
        fire, kind, alt = self._draw(tool, call_n)
        if fire >= self.rate:
            return fn(*args), None

        if kind == "latency":
            time.sleep(0.002)                      # token delay, not a real stall
            return fn(*args), (tool, "latency")

        if kind == "error":
            raise RuntimeError("injected tool failure in %s" % tool)

        # kind == "wrong": well-formed, plausible, incorrect.
        real = fn(*args)
        if tool == "classify":
            cats = [c for c in CATEGORIES if c != real[0]]
            return (cats[alt % len(cats)], "injected"), (tool, "wrong")
        if tool == "check_flags":
            return [], (tool, "wrong")             # drop the flags silently
        if tool == "lookup_policy":
            cats = [c for c in CATEGORIES if POLICY[c] is not real]
            return POLICY[cats[alt % len(cats)]], (tool, "wrong")
        if tool == "draft_reply":
            return real[0], (tool, "wrong")
        return real, (tool, "wrong")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def decision(out):
    """What the system actually did: route plus escalate-or-not."""
    return (out["status"], out["owner"])


def run(rows, schedule, rate, tripwire, types=FAULT_TYPES, engine="rules"):
    """Compare a clean run with a faulted run, review by review.

    Decision changes are NOT all equal, so they are counted separately:

      escalation_lost  clean sent it to a person, faulted did not. A human who was
                       going to see a liability case now never will. This is the
                       expensive failure and the only one worth a guardrail.
      misroute         both escalated, but to different teams. Costs a handover,
                       not a customer.
      crashed          a tool raised and the run died. LOUD, therefore cheap: you
                       find out immediately. Counted, never called silent.
    """
    crashed = faulted = 0
    esc_lost = esc_lost_caught = 0
    misroute = misroute_caught = 0
    false_alarms = 0

    for i, r in enumerate(rows):
        text, rating = r["text"], int(r["rating"])
        clean = run_triage(text, rating, engine=engine, tripwire=tripwire)
        inj = FaultInjector(schedule=schedule, rate=rate, review_idx=i, types=types)
        try:
            dirty = run_triage(text, rating, engine=engine,
                               injector=inj, tripwire=tripwire)
        except Exception:
            faulted += 1
            crashed += 1
            continue
        if not dirty["faults"]:
            continue
        faulted += 1

        if decision(clean) != decision(dirty):
            lost = clean["status"] == "ESCALATED" and dirty["status"] != "ESCALATED"
            if lost:
                esc_lost += 1
                if dirty["tripwire_fired"]:
                    esc_lost_caught += 1
            else:
                misroute += 1
                if dirty["tripwire_fired"]:
                    misroute_caught += 1
        elif dirty["tripwire_fired"] and not clean["tripwire_fired"]:
            false_alarms += 1

    silent = (esc_lost - esc_lost_caught) + (misroute - misroute_caught)
    live = faulted - crashed
    return dict(n=len(rows), faulted=faulted, crashed=crashed, live=live,
                esc_lost=esc_lost, esc_lost_caught=esc_lost_caught,
                esc_lost_silent=esc_lost - esc_lost_caught,
                misroute=misroute, misroute_caught=misroute_caught,
                silent=silent, false_alarms=false_alarms,
                silent_rate=(100.0 * silent / live) if live else 0.0)


def show(label, r):
    print("  %-26s %3d live | %2d crashed | %2d esc-lost | %2d misroute | "
          "%2d SILENT (%.0f%%)" % (label, r["live"], r["crashed"], r["esc_lost"],
                                   r["misroute"], r["silent"], r["silent_rate"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--schedule", default="A",
                    help="A was used while building. B and C were never looked at.")
    ap.add_argument("--rate", type=float, default=0.30)
    ap.add_argument("--set", default="eval",
                    choices=["eval", "holdout", "sector", "offdomain"],
                    help="eval and holdout are one operator in two time "
                         "periods. sector is seven other laundry operators, "
                         "offdomain is four apps with no custody of the "
                         "customer's goods. See agent/build_transfer_sets.py.")
    ap.add_argument("--json", action="store_true",
                    help="also write data/fault_findings.json for the charts")
    # Every silent-failure figure in this repo is the RULES engine being lied
    # to. Whether a model is more or less credulous when its own tools lie is a
    # different question and a better one. Added 28 Nov 2026.
    ap.add_argument("--engine", default="rules", choices=["rules", "llm"])
    ap.add_argument("--llm-provider", default=None)
    ap.add_argument("--llm-model", default=None)
    ap.add_argument("--llm-rpm", type=int, default=None)
    args = ap.parse_args()

    if args.engine == "llm":
        cfg = configure_llm(args.llm_provider, args.llm_model, args.llm_rpm)
        print("engine=llm  provider=%s  model=%s"
              % (cfg["provider"], cfg["model"]))

    path = os.path.join(HERE, "%s_set.csv" % args.set)
    if not os.path.exists(path):
        sys.exit("missing %s\nRun: python agent/%s" % (
            os.path.basename(path),
            "build_eval_set.py" if args.set in ("eval", "holdout")
            else "build_transfer_sets.py"))
    rows = load(path)

    print("=" * 78)
    print("FAULT INJECTION  -  %d reviews  -  schedule %s  -  fault rate %.0f%%"
          % (len(rows), args.schedule, args.rate * 100))
    print("=" * 78)
    print("\nEach review is run clean, then again with faults in front of its tools.")
    print("A SILENT failure is a changed decision that nothing flagged.\n")

    off = run(rows, args.schedule, args.rate, tripwire=False, engine=args.engine)
    on = run(rows, args.schedule, args.rate, tripwire=True, engine=args.engine)

    print("  %-26s %4s   %7s   %8s   %8s   %s"
          % ("", "live", "crashed", "esc-lost", "misroute", "silent"))
    print("1. WITHOUT the tripwire (the classifier is trusted)")
    show("no independent check", off)
    print("\n2. WITH the tripwire (raw text checked independently)")
    show("tripwire on", on)

    print("\n3. THE EXPENSIVE FAILURE, ON ITS OWN")
    print("   'esc-lost' = a human was going to see this, and now nobody is.")
    print("   no check : %2d lost, %2d caught -> %2d reach nobody"
          % (off["esc_lost"], off["esc_lost_caught"], off["esc_lost_silent"]))
    print("   tripwire : %2d lost, %2d caught -> %2d reach nobody"
          % (on["esc_lost"], on["esc_lost_caught"], on["esc_lost_silent"]))
    if off["esc_lost_silent"]:
        cut = 100.0 * (off["esc_lost_silent"] - on["esc_lost_silent"]) / off["esc_lost_silent"]
        print("   -> the tripwire removes %.0f%% of the failures it was built for," % cut)
        print("      for %d false alarms on correct decisions." % on["false_alarms"])
    print("   It does nothing about misrouting between teams, and was not meant to.")
    print("   That is the next thing to build, not a flaw in this one.")

    print("\n4. BY FAULT TYPE (tripwire on)")
    for t in FAULT_TYPES:
        r = run(rows, args.schedule, args.rate, tripwire=True, types=(t,),
            engine=args.engine)
        show(t, r)
    print("\n   latency is the control: it must change nothing.")
    print("   error is LOUD. It crashes the run, so you find out at once. Cheap.")
    print("   wrong is the dangerous one, and it is the one nobody tests for.")

    if args.json:
        import json
        out = {"schedule": args.schedule, "rate": args.rate, "set": args.set,
               "engine": args.engine,
               "model": LLM["model"] if args.engine == "llm" else None,
               "n": len(rows), "tripwire_off": off, "tripwire_on": on,
               "by_type": {t: run(rows, args.schedule, args.rate, True, (t,),
                                 engine=args.engine)
                           for t in FAULT_TYPES}}
        # One filename per schedule. Until 27 Nov 2026 every schedule wrote to
        # the same file, so `--schedule C --json` silently replaced the numbers
        # make_visuals.py draws from, and the chart would have disagreed with
        # the text with nothing raising an error. Schedule A keeps the plain
        # name because that is the file the charts read.
        # And one per ENGINE as well, added 28 Nov 2026. A model run must not
        # overwrite the rules numbers: make_visuals.py reads the plain name,
        # and the published silent-failure rate is the rules engine's.
        # The tag carries BOTH the engine and the dataset. It used to carry only
        # the engine, so `--set holdout` would have overwritten the eval results
        # with no error: the third time this file has had a silent-clobber bug,
        # after one per schedule and one per engine. Fixed 28 Nov 2026 before the
        # holdout was ever run, rather than after.
        tag = "" if args.engine == "rules" else "_" + re.sub(r"[^A-Za-z0-9-]", "_", LLM["model"])
        if args.set != "eval":
            tag += "_" + args.set
        name = ("fault_findings%s.json" % tag if args.schedule == "A"
                else "fault_findings%s_%s.json" % (tag, args.schedule))
        dest = os.path.join(os.path.dirname(HERE), "data", name)
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
        print("\n  wrote data/%s" % name)

    if args.engine == "llm":
        save_llm_cache()

    print("\n" + "=" * 78)
    print("""LIMITS

A 30% fault rate is far above anything real; it is set high to get a measurable
signal from 60 reviews, not to model production. The ranking of fault types is the
durable result, not the absolute percentage.

This measures the harness against its own clean run, so it says nothing about
whether the clean run was right. evals.py is the half that checks that.

Schedule A was visible while the tripwire was written. Schedules B and C were not
looked at until after it was frozen; run those for an honest figure.""")
    print("=" * 78)


if __name__ == "__main__":
    main()
