#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Is a model classifier less credulous than the keyword dictionary?

    python agent/engine_paired_test.py

Reads data/fault_summary*.json and compares engines PAIRED BY SCHEDULE.

WHY PAIRED, AND WHY THAT MATTERS

With three schedules this project reported the engine gap as "a direction, not
a result", on the grounds that the spread between schedules was wider than the
gap between engines. That was the wrong comparison and it understated a real
effect.

The spread between schedules is the variance of a single sample. It is not the
precision of the estimate, and it is removed by pairing, because a schedule is
a seed: schedule D faults the same reviews at the same calls for every engine.
The right unit is therefore the schedule, and with ten of them the test has
nine degrees of freedom.

More schedules cost no API calls at all, because every classification prompt is
already cached under a hash of (provider, model, prompt). There was no reason to
stop at three except that three was what had been run.

WHAT THIS DOES NOT DO

No correction for multiple comparisons, because there is one planned contrast:
rules against the mean of the models. The models are also compared with each
other, and that one is reported as a difference and not tested, because a
tenth of a point needs no test to be called small.
"""

import glob
import io
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")


def load():
    """Every engine, keyed by name, with one rate per (dataset, schedule) cell.

    Pairing on the cell rather than the schedule, added 28 Nov 2026 once the
    holdout was run. A cell is a dataset and a seed together, and it faults the
    same reviews the same way for every engine, so it is the unit. Two datasets
    of ten schedules give nineteen degrees of freedom instead of nine, and more
    to the point they stop the whole comparison resting on one set of 60
    reviews.
    """
    out = {}
    for f in sorted(glob.glob(os.path.join(DATA, "fault_summary*.json"))):
        d = json.load(io.open(f, encoding="utf-8"))
        eng = d.get("engine", "rules")
        dset = d.get("set", "eval")
        per = d["by_fault_per_schedule"]["wrong"]
        e = out.setdefault(eng, {"cells": [], "rate": {}, "silent": 0, "live": 0})
        for s in d["schedules"]:
            key = "%s/%s" % (dset, s)
            e["cells"].append(key)
            e["rate"][key] = per[s]["silent_rate"]
        w = d["by_fault_pooled"]["wrong"]
        e["silent"] += w["silent"]
        e["live"] += w["live"]
    for e in out.values():
        e["pooled"] = {"rate": 100.0 * e["silent"] / e["live"] if e["live"] else 0.0,
                       "silent": e["silent"], "live": e["live"]}
        e["schedules"] = e["cells"]
    return out


def paired(a, b, shared):
    """Mean difference a - b over shared schedules, with its t statistic."""
    diffs = [a["rate"][s] - b["rate"][s] for s in shared]
    n = len(diffs)
    mean = sum(diffs) / n
    if n < 2:
        return mean, None, None, n
    sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1))
    se = sd / math.sqrt(n)
    return mean, sd, (mean / se if se else float("inf")), n


def main():
    eng = load()
    if "rules" not in eng or len(eng) < 2:
        sys.exit("need the rules summary and at least one model. "
                 "Run agent/fault_summary.py and agent/fault_summary.py --model=...")
    models = [k for k in eng if k != "rules"]
    shared = [s for s in eng["rules"]["cells"]
              if all(s in eng[m]["rate"] for m in models)]
    sets = sorted({c.split("/")[0] for c in shared})

    print("=" * 72)
    print("ENGINE CREDULITY, PAIRED BY DATASET AND SCHEDULE")
    print("=" * 72)
    print("%d cells shared by every engine, across %d dataset(s): %s\n"
          % (len(shared), len(sets), ", ".join(sets)))
    print("  %-14s" % "cell" + "".join("%14s" % e[:13] for e in ["rules"] + models))
    for s in shared:
        print("  %-14s" % s + "".join("%13.1f%%" % eng[e]["rate"][s]
                                      for e in ["rules"] + models))
    print("  %-14s" % "pooled" + "".join("%13.1f%%" % eng[e]["pooled"]["rate"]
                                         for e in ["rules"] + models))

    # the planned contrast: rules against the mean of the models
    mean_model = {"rate": {s: sum(eng[m]["rate"][s] for m in models) / len(models)
                           for s in shared}}
    mean, sd, t, n = paired(eng["rules"], mean_model, shared)
    wins = sum(1 for s in shared if eng["rules"]["rate"][s] > mean_model["rate"][s])
    print("\n  RULES minus the mean of the %d model(s)" % len(models))
    print("    mean difference   %+.1f points" % mean)
    print("    sd across schedules %.1f, standard error %.1f" % (sd, sd / math.sqrt(n)))
    print("    t(%d) = %.2f" % (n - 1, t))
    print("    the dictionary is the more credulous engine in %d of %d cells"
          % (wins, n))

    if len(models) == 2:
        d, _, _, _ = paired(eng[models[0]], eng[models[1]], shared)
        print("\n  %s minus %s: %+.1f points pooled difference, reported and not tested"
              % (models[0], models[1],
                 eng[models[0]]["pooled"]["rate"] - eng[models[1]]["pooled"]["rate"]))
        print("    mean per-schedule difference %+.1f points" % d)

    out = {"cells": shared, "datasets": sets,
           "per_schedule": {e: eng[e]["rate"] for e in eng},
           "pooled": {e: eng[e]["pooled"]["rate"] for e in eng},
           "rules_minus_models": {"mean": round(mean, 4), "sd": round(sd, 4),
                                  "se": round(sd / math.sqrt(n), 4),
                                  "t": round(t, 4), "df": n - 1,
                                  "rules_worse_in": wins, "of": n},
           "note": "Paired by schedule. A schedule is a seed and faults the same "
                   "reviews the same way for every engine, so it is the unit."}
    dest = os.path.join(DATA, "engine_paired_test.json")
    io.open(dest, "w", encoding="utf-8").write(json.dumps(out, indent=1, sort_keys=True))
    print("\nwrote data/engine_paired_test.json")


if __name__ == "__main__":
    main()
