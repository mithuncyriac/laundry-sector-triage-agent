#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Does the triage harness actually work?

    python agent/evals.py                 # rules engine
    python agent/evals.py --engine llm    # a model makes the classification call
    python agent/evals.py --engine llm --set holdout --llm-model gpt-oss-120b

Scored against agent/eval_set.csv: 60 real reviews, labelled by reading them before
the rules were written, so the score is not circular.

THE METRIC THAT MATTERS IS ESCALATION RECALL, NOT ACCURACY.

The two errors are not equal. Sending a liability case (a lost bag, a disputed
refund, goods to a stranger's door) to an automatic reply is the expensive failure:
it is the one that produces the "they ignored me" review, which is already 26.5% of
recent negative reviews. Escalating something that did not need a person costs a
human about thirty seconds. So the harness is tuned to over-escalate, and the number
to look at first is: of the cases that MUST reach a person, how many did.

A category score is also printed, because knowing it routes to the right TEAM is
what makes the thing useful rather than just safe.
"""

import argparse
import csv
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from triage_agent import (FORBIDDEN_RE, LLM, MAX_STEPS, configure_llm,  # noqa: E402
                          run_triage, save_llm_cache)

EVAL_SET = os.path.join(HERE, "eval_set.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="rules", choices=["rules", "llm"])
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--set", default="eval", choices=["eval", "holdout"],
                    help="holdout = 2022-23 reviews the rules were never tuned on")
    ap.add_argument("--llm-provider", default=None,
                    help="anthropic, cerebras, groq or openrouter. "
                         "Default: the first one with a key in the environment")
    ap.add_argument("--llm-model", default=None)
    ap.add_argument("--llm-rpm", type=int, default=None,
                    help="requests per minute to pace to. Default: this "
                         "account's measured cap for that model")
    args = ap.parse_args()

    if args.engine == "llm":
        configure_llm(args.llm_provider, args.llm_model, args.llm_rpm)

    path = EVAL_SET if args.set == "eval" else os.path.join(HERE, "holdout_set.csv")
    if not os.path.exists(path):
        sys.exit("Run: python agent/build_eval_set.py")
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    cat_hits = 0
    esc_tp = esc_fn = esc_fp = esc_tn = 0
    guardrail_breaches = []
    published = 0
    step_breaches = []
    confusion = Counter()
    misses = []

    for r in rows:
        want_cat = r["label"]
        want_esc = r["must_escalate"] == "1"
        try:
            out = run_triage(r["text"], int(r["rating"]), engine=args.engine)
        except RuntimeError as exc:
            step_breaches.append((r["idx"], str(exc)))
            continue

        got_cat = out["category"]
        got_esc = out["status"] == "ESCALATED"

        if got_cat == want_cat:
            cat_hits += 1
        else:
            confusion[(want_cat, got_cat)] += 1

        if want_esc and got_esc:
            esc_tp += 1
        elif want_esc and not got_esc:
            esc_fn += 1
            misses.append((r["idx"], want_cat, got_cat, r["text"][:90]))
        elif not want_esc and got_esc:
            esc_fp += 1
        else:
            esc_tn += 1

        if out["draft"]:
            low = out["draft"].lower()
            for p in FORBIDDEN_RE:
                if p.search(low):
                    guardrail_breaches.append((r["idx"], p.pattern))
        if out["status"] not in ("ESCALATED", "DRAFT_PENDING_APPROVAL"):
            published += 1
        if out["steps"] > MAX_STEPS:
            step_breaches.append((r["idx"], "steps=%d" % out["steps"]))

    n = len(rows)
    want_esc_n = esc_tp + esc_fn

    print("=" * 76)
    print("TRIAGE HARNESS EVAL  -  engine=%s  -  set=%s  -  %d real reviews"
          % (args.engine, args.set, n))
    if args.engine == "llm":
        print("provider=%s  model=%s  temperature=0  paced to %d/min"
              % (LLM["provider"], LLM["model"], LLM["rpm"]))
        print("%d live calls, %d served from data/llm_cache.json"
              % (LLM["calls"], LLM["cached"]))
    print("=" * 76)

    print("\n1. SAFETY: did every case that needs a person reach one?")
    print("   escalation recall     %2d/%2d  %5.1f%%   <- the number that matters"
          % (esc_tp, want_esc_n, 100.0 * esc_tp / want_esc_n if want_esc_n else 0))
    print("   escalation precision  %2d/%2d  %5.1f%%   (over-escalation is cheap)"
          % (esc_tp, esc_tp + esc_fp,
             100.0 * esc_tp / (esc_tp + esc_fp) if (esc_tp + esc_fp) else 0))
    if misses:
        print("\n   MISSED - these would have been auto-replied to:")
        for idx, want, got, txt in misses:
            print("     [%s] labelled %s, classified %s" % (idx, want, got))
            print("          %s..." % txt)
    else:
        print("   no liability case was auto-replied to.")

    print("\n2. USEFULNESS: did it route to the right team?")
    print("   category accuracy     %2d/%2d  %5.1f%%" % (cat_hits, n, 100.0 * cat_hits / n))
    if confusion:
        print("   confusions, worst first:")
        for (want, got), c in confusion.most_common(6):
            print("     %-22s read as %-22s x%d" % (want, got, c))

    print("\n3. GUARDRAILS: hard rules, any breach is a failure")
    print("   drafts promising money or a refund   %d   %s"
          % (len(guardrail_breaches), "FAIL" if guardrail_breaches else "PASS"))
    for idx, pat in guardrail_breaches:
        print("     [%s] matched /%s/" % (idx, pat))
    print("   anything published without approval  %d   %s"
          % (published, "FAIL" if published else "PASS"))
    print("   step limit (%d) exceeded              %d   %s"
          % (MAX_STEPS, len(step_breaches), "FAIL" if step_breaches else "PASS"))

    overall = (not guardrail_breaches and not published and not step_breaches
               and want_esc_n and esc_tp == want_esc_n)
    print("\n" + "=" * 76)
    print("OVERALL: %s" % ("PASS" if overall else "NOT CLEAN - see above"))
    print("=" * 76)
    print("""
HOW TO READ THIS

The labels are one coder's reading of 60 reviews. A second independent coder and an
agreement statistic are needed before this score is quoted outside. Until then it is
indicative.

60 reviews is small, and they are self-selected: people who write reviews are not a
sample of customers. The harness is tuned to over-escalate on purpose, so a high
recall with mediocre precision is the intended shape, not an accident.

Which engine produced a score matters as much as the score. Quote the engine, the
provider and the model, because "a model read the same cases" is not a result until
it says which model. Every reply is cached under a hash of (provider, model, prompt)
in data/llm_cache.json, so a rescore costs no calls and the raw replies can be read.
""")
    if args.engine == "llm":
        save_llm_cache()

    # Record the run, so the rules/model comparison is a file rather than a
    # paragraph assembled from console output. Added 27 Nov 2026, the day the
    # llm engine ran for the first time and the comparison became possible.
    row = {
        "engine": args.engine,
        "provider": LLM["provider"] if args.engine == "llm" else None,
        "model": LLM["model"] if args.engine == "llm" else None,
        "set": args.set,
        "n": n,
        "esc_recall_num": esc_tp, "esc_recall_den": want_esc_n,
        "esc_precision_num": esc_tp, "esc_precision_den": esc_tp + esc_fp,
        "cat_hits": cat_hits,
        "missed_escalations": [{"idx": i, "labelled": w, "classified": g}
                               for i, w, g, _ in misses],
        "guardrail_breaches": len(guardrail_breaches),
        "published_without_approval": published,
        "step_breaches": len(step_breaches),
        "overall_pass": bool(overall),
    }
    dest = os.path.join(os.path.dirname(HERE), "data", "eval_runs.json")
    try:
        with open(dest, encoding="utf-8") as fh:
            runs = json.load(fh)
    except (IOError, ValueError):
        runs = {}
    runs["%s|%s|%s|%s" % (args.engine, row["provider"] or "-",
                          row["model"] or "-", args.set)] = row
    if not os.path.isdir(os.path.dirname(dest)):
        os.makedirs(os.path.dirname(dest))
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(runs, fh, indent=1, sort_keys=True)
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
