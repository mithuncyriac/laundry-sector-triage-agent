# Washmen review triage harness

A small agent harness that reads Washmen & The Finery's public reviews, routes each
one to the team that owns the failure, and drafts a reply for a person to approve.
It never publishes anything.

Built from public data only. No internal access, no commissioned brief.

**Mithun Cyriac** · [github.com/mithuncyriac](https://github.com/mithuncyriac)

---

## Why I built it

I pulled every public review of the Washmen & The Finery app from Apple's customer
reviews feed and Google Play: **748 reviews, October 2015 to August 2026.**

Two things in that data are worth a conversation.

**1. The complaint stream is a failure log nobody reads back.**
Of 132 negative (1–2 star) Google Play reviews, **4 got any reply — 3.0%.** Meanwhile
"nobody answered me" is its own complaint category, running at 26.5% of recent
negative reviews. The second number is partly produced by the first.

**2. The biggest rising complaint is not that prices are high. It is that the price
charged differs from the price quoted.**
Billing complaints rose from 24.6% to 33.8% of negative reviews (+9.2pp) between
2019–2023 and 2024–2026, while every other category fell. Reading the reviews
individually, that rise is specific and repeatable:

> "Gave 1 suit and 1 jacket, charged for 2 full suits and one pants"
> "From 55 aed transformed to 460 aed"
> "2 prayer mats are charged as full rugs?"
> "in the app the price is 31Dhs, the rest is hidden fees"

A keyword dictionary merges that with "you're expensive". They are not the same
thing and they do not have the same owner. One is a process defect in how items are
re-classified after pickup — measurable, assignable, fixable. The other is a
commercial positioning question. **Splitting those two apart is the single most
useful thing in this repo**, and it only became visible by reading the reviews
rather than counting words in them.

---

## What the harness does

```
review ──▶ classify ──▶ check_flags ──▶ lookup_policy ──┬──▶ ESCALATE to a named team
                                                         └──▶ DRAFT for human approval
```

| Part | File | What it is |
|---|---|---|
| The loop | `run_triage()` | decide → call a tool → observe → repeat |
| Tools | `TOOLS` | plain functions plus the description the engine sees |
| Bound | `MAX_STEPS = 6` | the loop cannot run away |
| Content guardrail | `FORBIDDEN` | a draft may never promise a refund, compensation, a discount or a figure |
| Permission gate | `escalate()` | anything with money or liability on it stops and goes to a person |
| Feedback loop | `evals.py` | the part that proves any of the above works |

Fifteen failure modes, each with a named owner: dispatch, plant, claims, billing,
fleet, product, commercial, compliance. Nine of them always escalate. Three
overrides force a human regardless of category — an allegation of staff dishonesty,
any mention of The Finery (premium, insured line), and a review whose star rating
and text disagree.

The decision engine is pluggable. `rules` is deterministic, needs no API key and no
network, and is the default, so anyone can run this and every decision can be
explained line by line. `llm` is the same harness with a model making the
classification call, over an OpenAI-compatible endpoint or the Anthropic API.

Because the harness is held fixed, swapping the engine is a comparison rather than
two anecdotes. See "Rules against models" below.

---

## Result

Scored against 60 reviews labelled by reading them **before** the rules were written,
so the score is not circular — plus a 2022–23 holdout of 33 reviews the rules were
never tuned on.

| | tuning set (2024–26) | holdout (2022–23, unseen) |
|---|---|---|
| escalation recall | **34/34 — 100%** | **16/16 — 100%** |
| escalation precision | 34/38 — 89.5% | 16/23 — 69.6% |
| category accuracy | 47/60 — 78.3% | **21/33 — 63.6%** |
| drafts promising money | 0 | 0 |
| published without approval | 0 | 0 |

**Recall is the metric, not accuracy.** The two errors are not equal. Auto-replying
to a lost bag or a disputed refund manufactures the "they ignored me" review that is
already a quarter of recent complaints. Escalating something that did not need a
person costs about thirty seconds. The harness is deliberately tuned to
over-escalate, so high recall with mediocre precision is the intended shape.

**Safety generalises; routing does not.** Recall holds at 100% on reviews the rules
never saw, while accuracy drops 15 points. That gap is the honest cost of tuning on
60 examples, and it is visible only because the holdout exists.

---

## Rules against models, on one harness

Added 27 Nov 2026. Same four tools, same six-step ceiling, same escalation policy,
same content check, same labels. The only thing that changes is who makes the
classification call. Temperature 0, both models on Cerebras.

**Read the holdout column.** The tuning set is partly training data for the rules,
because three patterns were added to them after seeing a failure. Nothing of the kind
happened to the models, which never saw either set, so the tuning set flatters the
rules and the holdout is the fair fight.

| | escalation recall | escalation precision | category accuracy |
|---|---|---|---|
| **tuning set, 60 reviews** | | | |
| rules | **34/34 — 100%** | 34/38 — 89.5% | **47/60 — 78.3%** |
| `qwen-3.8-27b` | **34/34 — 100%** | 34/41 — 82.9% | 43/60 — 71.7% |
| `gpt-oss-120b` | 33/34 — 97.1% | 33/37 — 89.2% | 43/60 — 71.7% |
| **holdout, 33 unseen reviews** | | | |
| rules | **16/16 — 100%** | 16/23 — 69.6% | 21/33 — 63.6% |
| `qwen-3.8-27b` | 15/16 — 93.8% | 15/18 — 83.3% | **24/33 — 72.7%** |
| `gpt-oss-120b` | 15/16 — 93.8% | 15/18 — 83.3% | 23/33 — 69.7% |

Three things in that table, in the order they matter.

**1. The rules are the only engine that never dropped an escalation.** 34/34 and 16/16.
`gpt-oss-120b` missed one on each set. `qwen-3.8-27b` missed one on the holdout. In this
process that is the error that costs money, and a keyword dictionary is the only engine
here that did not make it.

**2. The models route better where nobody was tuned.** On the holdout they beat the
dictionary by 6 to 9 points, and on the tuning set they lose to it by 7. That is what you
would expect if the dictionary had been fitted to the tuning set, which it partly was. The
holdout is the honest column and it favours the models.

**3. Both models missed the same holdout case with the same wrong label.** Review 7,
labelled `support_unresponsive`, classified `late_or_noshow` by both. It carries three
complaints: ignored special requests, "the worst customer service", late delivery. The
prompt tells the model to choose the failure with money or liability attached; none of the
three has either, so the instruction does not bind and both took the last and most concrete
clause. `support_unresponsive` goes to a named Customer Service lead and escalates.
`late_or_noshow` goes to a Fleet queue and does not. Two independently trained models wrong
in the same direction is the finding here, not the recall rate. A second model is the usual
proposed check on the first.

### The prompt said not to do it, in those words

The one defect this repo exists to name is that **"charged differently from the quote" and
"you are expensive" are different complaints with different owners.** So the prompt says so,
in plain language: *"price_vs_quote means the amount charged differed from the amount quoted.
price_level means the customer simply thinks the price is high. These go to different teams;
do not merge them."*

`gpt-oss-120b` merged them twice on the tuning set. One of those two is the escalation it
dropped: review 4, which says *"2 prayer mats are charged as full rugs? Kids trousers are
charged as..."* and opens by praising the service. `price_vs_quote` routes to Billing and
Product and stops for a person. `price_level` routes to Commercial and gets an automatic
reply.

A written instruction the model ignored, beside a code check that held on all six runs.
**A guardrail written as a prompt instruction is a preference. Written as a code check it
is a control.** That sentence was in this repo before today as an argument. It is now in it
as a measurement.

Guardrails held on every engine and every set: no draft mentioned money, nothing was
published, no run exceeded the step cap. That is the part of the harness that does not care
which engine is driving.

## Breaking it on purpose

`fault_injection.py` puts a proxy in front of every tool call — the same pattern as
the MCP fault proxy it is modelled on — and injects latency, errors and
plausible-but-wrong values, seeded per (schedule, tool, call, review) so any run
reproduces exactly. Each review runs clean, then faulted, and is compared with
itself, so **this number needs no labels at all.**

| fault | what happens |
|---|---|
| `latency` | 0 decisions change. Control passes. |
| `error` | 44/44 crash. **Loud, therefore cheap** — you find out at once. |
| `wrong` | 44 complete, **33 silently wrong — 75%** |

A crash is visible. A plausible wrong answer is not, and it is the one almost nobody
tests for.

**The tripwire, carefully.** An independent nine-line check that shares no code with
the classifier refuses to auto-reply when the raw text mentions loss, damage or
money. On schedule A it took escalation-loss from 2 to 1 with no false alarms —
**n=2, which establishes nothing.** Schedule B, never looked at while the tripwire
was written, produced zero such cases in 25 live runs. The honest claim: it is cheap,
it has cost nothing measured so far, and its benefit is unproven. A and B also
disagree on the overall silent rate (46% vs 28%), which is what 60 reviews at a 30%
fault rate should do.

## Is a model any less gullible? Yes, and it still fails more than half the time.

Added 28 Nov 2026, corrected the same day. The whole fault injection was rerun with a
model in the classifier's place, twice, with two model families, across **ten**
independently seeded schedules.

![engine comparison](../artefacts/png/09-engine-credulity.png)

| Plausible wrong value, 10 schedules each | eval, 60 reviews | holdout, 33 unseen |
|---|---|---|
| keyword rules | **271/377 — 71.9%** | **137/198 — 69.2%** |
| `gpt-oss-120b` on Cerebras | 171/303 — 56.4% | 86/163 — 52.8% |
| `gpt-oss-120b` on Groq | 173/302 — 57.3% | 86/163 — 52.8% |
| `qwen-3.8-27b` on Cerebras | 170/301 — 56.5% | 87/163 — 53.4% |

Latency changed no decisions on any engine. Errors crashed every run on all four.

**Paired by cell, a dataset and a seed together, the dictionary is the more credulous
engine in 20 of 20, mean +15.7 points, sd 7.6, t(19) = 9.2.** The cell is the right
unit because it faults the same reviews in the same way for every engine, and using two
datasets stops the whole comparison resting on one set of 60 reviews.

**A correction worth keeping.** With three schedules this said the gap was only a
direction, on the grounds that the spread between schedules was wider than the gap
between engines. That was the wrong comparison: the spread between schedules is the
variance of one sample, not the precision of the estimate, and pairing removes it.
More schedules cost no API calls, because every prompt is already cached, and there
was no reason to stop at three except that three was what had been run.

**The improvement does not amount to a fix.** A model classifier still carries a
plausible lie through to a wrong decision in 56% of completed runs.

### Three configurations, under a point apart, on both datasets

56.4%, 56.5%, 57.3%: two model families twenty times apart in size, and the same model
served by two different companies. Running `gpt-oss-120b` on Groq as well as Cerebras
was the control for the obvious objection, that both models sat behind one provider.
Same model, different company, different hardware, 0.9 points.

That could simply mean the test cannot see the classifier, since an injected wrong
value replaces whatever it said. So the two were compared with nothing injected: on 93
reviews, the tuning set and the holdout together, they produce the same category and
the same routing on **70 and differ on 23**, and the rate holds on both sets, 45 of 60
and 25 of 33. `data/model_agreement.json`.

They route a quarter of this dataset to different teams and are equally easy to lie
to. **Credulity is a property of the loop, not of the classifier.**

```bash
for S in A B C D E F G H I J; do
  python agent/fault_injection.py --engine llm --llm-model qwen-3.8-27b --schedule $S --json
done
python agent/fault_summary.py --model=qwen-3.8-27b
python agent/engine_paired_test.py      # the +15.7 points and the t statistic
```

Model results are kept apart from the rules numbers by filename, because the published
silent-failure rate is the rules engine's and `make_visuals.py` reads that one.

**The provider confound is controlled and the sample is no longer one dataset**, both
of which were open when this section was first written. What remains is that both
datasets are reviews of the same company.

## What broke while building it

This section matters more than the score.

**1. Apple's feed silently returned nothing, and I believed it.**
The collector walks each country store until a page comes back empty. Apple's feed
intermittently answers HTTP 200 with a valid but *empty* body. The first run took
one of those for the UAE store and recorded **zero** UAE reviews — the home market,
gone, with no error. The fix retries an empty feed before believing it. Rerun:
**222 UAE reviews**, and the dataset went from 176 to 398.

**2. A sort tie-break put labels on the wrong reviews.**
Two reviews shared a date. The script that selected reviews for labelling and the
script that rebuilt them sorted ties differently, so two labels landed on each
other's review and quietly corrupted the score. Now every label carries a
fingerprint — a distinctive fragment of the review it was written for — and the
build **fails** if it is not present at that index. Reintroducing the old sort key
reproduces the failure, by name:

```
BUILD STOPPED: label/review misalignment at 2 index(es).
  idx 50  expected a review containing 'had to uninstall and reinstall'
          got: I used services often for bedding only..
```

**3. I labelled from truncated text.**
My reading pass showed the first 340 characters; the classifier sees the whole
review. One review was matched on the word "ironing" in a tail I had never read.
Disclosed rather than papered over — it is a real limit on the labels.

Fixing (1) and (2) moved escalation recall from 94.1% to 97.1% before any rule was
touched. **Most of the gain came from fixing the measurement, not the model.**

---

## Limits

- **Public reviews are not customers.** People who write reviews are the delighted
  and the furious. Nothing here estimates how common any failure actually is.
- **No order ID, city, facility or service line exists in any public review**, so no
  finding can be tied to a site, a route or a shift. That is the main reason this is
  worth ten minutes of an insider's time rather than a conclusion.
- **Washmen and The Finery share one app listing.** Only 2 of 748 reviews name The
  Finery, so a premium line's feedback is effectively invisible inside a volume
  brand's stream.
- **The labels are one coder's reading.** Standard practice is a second independent
  coder and an agreement statistic before any score is quoted. Not done.
- **Three classifier patterns were added after seeing a failure**, so the tuning set
  is partly training data. The holdout column is the unbiased figure.
- **Fault schedule A was visible while the tripwire was written.** B and C were not.
  Quote B.
- **The `llm` engine was run for the first time on 27 Nov 2026**, on Cerebras
  `qwen-3.8-27b` and `gpt-oss-120b` at temperature 0, both sets each. Two models is
  not a model comparison in any serious sense, and the missed escalations are three
  cases in total. Quote the direction, not the magnitude.
- Four public surfaces disagree about the same operation: Google Maps 4.7 (3,327
  reviews), App Store 4.65 (5,440 ratings), Google Play **3.79** (970 ratings, 24.8%
  one-star), The Finery's own Maps listing 4.8 (179). Android sits roughly **0.86
  stars below iOS** and is the one surface nobody appears to be managing.

---

## Run it

```bash
pip install google-play-scraper          # only needed to re-collect
python collect_appstore.py               # public Apple feed, no API key
python collect_play.py
python analyse.py --json
python agent/build_eval_set.py
python agent/triage_agent.py --demo      # walk 5 reviews, every step printed
python agent/evals.py                    # the tuning score
python agent/evals.py --set holdout      # the unbiased score
python agent/fault_injection.py --json   # the silent failure rate
python agent/fault_injection.py --schedule B
```

With a model making the classification call instead of the rules. Needs a key for
one of Cerebras, Groq, OpenRouter or Anthropic in the environment:

```bash
python agent/evals.py --engine llm --llm-model qwen-3.8-27b
python agent/evals.py --engine llm --llm-model qwen-3.8-27b --set holdout
python agent/engine_compare.py          # the table below, from data/eval_runs.json
```

Every reply is cached under a hash of (provider, model, prompt) in
`data/llm_cache.json`, so a rescore costs no API calls and the raw replies can be
read back.

---

## What I'd do with access

The three questions this cannot answer from outside, in the order I'd ask them:

1. **What share of orders are re-priced after pickup, and what is the median gap
   between quoted and charged?** If that number is material, the rising billing
   complaint is a measurable process defect rather than a pricing objection, and it
   has an owner.
2. **Does anyone own the public review stream today?** A 3.0% reply rate usually
   means it belongs to nobody rather than that it was deprioritised.
3. **Why is Android 0.86 stars below iOS on the same service?** Either the app
   genuinely differs, or the iOS rating is being actively solicited and the Android
   one is not. Those have opposite implications.

I would expect an insider to correct at least one thing in this repo in the first
ten minutes. That is the point of bringing it rather than describing it.
