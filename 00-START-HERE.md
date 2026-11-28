# Washmen & The Finery — an outside-in operations study

![](artefacts/cover.png)

An operations analysis of a Dubai laundry business built entirely from public data,
with a working agent harness attached. No internal access, nobody commissioned it.

> **A note on the pictures.** Every chart and diagram in `artefacts/` is generated
> by `make_visuals.py` from `data/findings.json` and `data/fault_findings.json`.
> None is drawn by hand or by an image model. A generated chart invents its numbers,
> which would destroy the one property this project has — that every figure rebuilds
> from raw data with one command. The cover above is the single exception: it is
> decorative, and it claims nothing.

**Mithun Cyriac** · [github.com/mithuncyriac](https://github.com/mithuncyriac)

---

## What is here, in the order it was built

| # | Step | Output |
|---|---|---|
| 1 | Collect every public review | `collect_appstore.py`, `collect_play.py` → **748 reviews**, Oct 2015 – Aug 2026 |
| 2 | Code and validate them | `analyse.py` → `data/findings.json` |
| 3 | Bound the operation | `capacity_model.py` → orders/day with a sensitivity sweep |
| 4 | Map the process | `make_bpmn.py` → BPMN swimlanes with failure points sized by the data |
| 5 | Scope and time it | `make_visuals.py` → SIPOC, value stream map, four charts |
| 6 | Build something that uses it | `agent/` → review triage harness + evals |
| 7 | Break it on purpose | `agent/fault_injection.py` → silent failure rate |
| 8 | Write it up | `02-teardown.md`, `03-outreach.md`, `04-before-you-send.md`, `SOURCES.md` |

Rebuild everything:

```bash
pip install google-play-scraper
python collect_appstore.py && python collect_play.py
python analyse.py --json
python capacity_model.py
python make_bpmn.py
python agent/build_eval_set.py
python agent/evals.py
python agent/evals.py --set holdout
python agent/fault_injection.py --json
python make_visuals.py
```

---

## The four things the data says

**1. The written reviews broke in 2024.** Mean rating of written reviews fell from
~3.0–3.75 across 2015–2023 to **1.53 in 2024**, and the 1-star share went from 38.9%
to 82.4%. → `artefacts/01-rating-collapse.svg`

**2. One operation, four public scores.** Google Maps 4.7 (3,327), The Finery 4.8
(179), App Store 4.65 (5,440), **Google Play 3.79** (970, 24.8% one-star). Android
sits 0.86 stars below iOS for the same service and is the one surface that looks
unmanaged. → `artefacts/02-four-surfaces.svg`

**3. Only one complaint is rising**, and it is not the obvious one. Billing went
24.6% → 33.8% of negatives (+9.2pp) while everything else fell. Reading the reviews
individually splits that in two: *"you charged me more than the app quoted"* is a
process defect with an owner; *"you are expensive"* is a commercial question. A word
count merges them and loses the finding. → `artefacts/03-complaint-shift.svg`

**4. Nobody is reading the complaints.** 4 of 132 negative Play reviews got any
reply — **3.0%** — while "nobody answered me" is itself 26.5% of recent negatives.
The second number is partly produced by the first.

---

## Process artefacts

| Artefact | What it shows | File |
|---|---|---|
| **BPMN** | As-is order journey across Customer / Fleet / Plant / Support, with each failure point sized by its share of recent negative reviews | `artefacts/washmen-order-journey-as-is.drawio` / `.svg` |
| **SIPOC** | The boundary of the process — suppliers, inputs, the eight steps, outputs, customers | `artefacts/05-sipoc.svg` |
| **Value stream map** | Cycle time per step, with **6 of 9 steps marked not measurable from outside** | `artefacts/06-value-stream-map.svg` |

The value stream map is deliberately not filled in with estimates. A VSM needs cycle
and wait time per step; public data gives neither for anything inside the plant.
Inventing them would make the map look finished and be wrong. The honest version
doubles as the week-one measurement plan, which is the more useful object.

---

## The agent harness

`agent/` holds a triage harness that reads a review, routes it to the team that owns
the failure, escalates anything with money or liability on it to a person, and
drafts a reply for approval. **It never publishes — there is no code path that does.**

Scored against 60 reviews labelled by reading them *before* the rules were written:

| | tuning set (2024–26) | holdout (2022–23, never seen) |
|---|---|---|
| escalation recall | **34/34 — 100%** | **16/16 — 100%** |
| escalation precision | 34/38 — 89.5% | 16/23 — 69.6% |
| category accuracy | 47/60 — 78.3% | **21/33 — 63.6%** |
| guardrail breaches | 0 | 0 |

**Safety generalises; routing does not.** Recall holds at 100% on reviews the rules
never saw, while accuracy drops 15 points. That gap is the honest cost of tuning on
60 examples, and it is visible only because the holdout exists.

### Breaking it on purpose

`fault_injection.py` puts a proxy in front of every tool call and injects latency,
errors and plausible-but-wrong values, seeded so runs reproduce exactly.

| fault | what happens |
|---|---|
| `latency` | 0 decisions change. Control passes. |
| `error` | 44/44 crash. **Loud, therefore cheap** — you find out at once. |
| `wrong` | 44 run to completion, **33 silently wrong — 75%** |

That is the number worth having. A crash is visible; a plausible wrong answer is not.

**On the tripwire, which is where I have to be careful.** The harness carries an
independent nine-line check that shares no code with the classifier and refuses to
auto-reply when the raw text mentions loss, damage or money. On fault schedule A it
took the expensive failure — a liability case that stops escalating — from 2 to 1,
with no false alarms. **That is n=2, which establishes nothing.** Running schedule B,
which was never looked at while the tripwire was written, produced *zero* such cases
in 25 live runs, so it gave the check nothing to catch. The honest statement is that
the tripwire is cheap and costs no false alarms in anything measured so far, and its
benefit is unproven. Schedules A and B also disagree on the overall silent rate (46%
vs 28%), which is what a 60-review sample at a 30% fault rate should be expected to
do.

Neither schedule's check does anything about misrouting between teams, which is most
of the volume. That is the next thing to build, not a flaw in this one.

---

## What broke while building it

Three errors in my own measurement, all now guarded:

1. **Apple's feed returned HTTP 200 with an empty body** and the collector believed
   it, silently deleting the entire UAE store. Fixed by retrying empty feeds: the
   dataset went 176 → 398 and recovered 222 UAE reviews.
2. **A sort tie-break put two labels on the wrong reviews.** Every label now carries
   a fingerprint of the review it belongs to and the build fails on mismatch —
   reverting the old sort key reproduces the failure by name.
3. **I labelled from text truncated at 340 characters** while the classifier reads
   the whole review. Disclosed, not papered over.

Fixing the measurement moved escalation recall from 94.1% to 97.1% before a single
rule changed.

---

## On the data, before anyone publishes this

The derived tables in `data/*.csv` carry **no reviewer identities** — review id,
rating, date, app version and text only. That is deliberate and it is all the
analysis needs.

The raw Apple feed responses in `data/appstore_raw/` **do** carry each reviewer's
display name and a link to their Apple profile. They are kept locally as the
provenance trail behind every figure, and they are **gitignored**. Publishing them
would attach named individuals to a public critique of a named company, which is a
different act from analysing public ratings in aggregate. Anyone re-running
`collect_appstore.py` regenerates them in minutes.

Both review feeds are public endpoints read at ordinary rates. Even so, check the
platform terms before publishing a repo that redistributes review text at volume,
and consider sharing a private link first rather than a fully public one.

---

## Limits

- Public reviews are not customers. Reviewers are the delighted and the furious.
- **No order ID, city, facility or service line exists in any public review**, so no
  finding can be attributed to a site, a route or a shift.
- Washmen and The Finery share one app listing; only 2 of 748 reviews name The Finery.
- Labels are one coder's reading. A second coder and an agreement statistic are
  needed before any score is quoted externally.
- Three classifier patterns were added after seeing a failure, so the tuning set is
  partly training data. The holdout column above is the unbiased figure.
- The optional LLM engine **has not been run**. Only the rules scores are quoted.
- A day-of-week effect was looked for and **not found** (37.7%–52.9% against a 45.9%
  baseline, inside noise), so no day-based prediction is made.
- Washmen's own public statements disagree on plant size: the careers advert says
  four facilities and 50,000+ sq ft, the App Store listing says "our 45,000 ft²
  facility", singular. Reported, not resolved.

---

## What I'd do with access

1. **What share of orders are re-priced after pickup, and what is the median gap
   between quoted and charged?** If material, the rising complaint is a measurable
   process defect, not a pricing objection.
2. **Does anyone own the public review stream?** A 3.0% reply rate usually means it
   belongs to nobody.
3. **Why is Android 0.86 stars below iOS?** Either the app differs, or iOS ratings
   are being solicited and Android's are not. Opposite implications.

I would expect someone inside to correct at least one thing here in the first ten
minutes. That is the reason to bring it rather than describe it.
