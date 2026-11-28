# UAE pickup-and-return laundry: a sector study, and an agent that was broken on purpose

**2,862 written App Store reviews across eight operators**, a four-tool triage agent
built on one of them, and a fault-injection study of that agent.

Public data only. No API key, no vendor, no internal access, nothing commissioned.
Every figure is generated from a result file by a script, and every number in the
write-ups is read from a JSON file rather than typed from a console.

---

## The three findings

**1. Every operator's written reviews are worse than its advertised rating**, by 0.77
to 2.44 stars. Not one exception across six operators with enough data.

![the gap](artefacts/png/07-sector-gap.png)

Tapping a star is free. Writing a paragraph costs five minutes, and people spend five
minutes when something went wrong. The storefront number and the sentences underneath
it are averages over two different populations of customer.

**2. The 2024 decline is not market-wide.** Two operators fell by more than a full star
while two held or rose, in the same city over the same years, doing the same job.

![the trend](artefacts/png/08-sector-trend.png)

If the city were the problem, everyone in the city would have the problem.

**3. A plausible wrong value from a tool leaves an agent silently wrong about seven
times in ten.** Slow tools changed no decisions. Errors crashed every run, which is the
cheap failure because you find out at once.

![fault injection](artefacts/png/04-fault-injection.png)

---

## The agent

A bounded harness that routes a complaint to the team that owns the failure, or drafts
a reply for a person to approve.

| Part | Where | What it is |
|---|---|---|
| The loop | `agent/triage_agent.py`, `run_triage()` | decide, call a tool, observe, repeat |
| Tools | `TOOLS` | classify, check flags, look up policy, draft |
| Bound | `MAX_STEPS = 6` | the loop cannot run away |
| Guardrail | `FORBIDDEN` | a draft may never promise a refund, compensation, a discount or a figure |
| Permission gate | `escalate()` | anything with money or liability on it stops and goes to a person |
| Feedback loop | `agent/evals.py` | the part that proves any of the above works |

**There is no code path in this repository that publishes anything.** Not a policy. No
function posts.

### Scored, on a set labelled before the rules were written

60 reviews hand-labelled by reading them first, plus a 33-review holdout from 2022 to
2023 the rules never saw.

| Holdout, 33 unseen reviews | escalation recall | category accuracy |
|---|---|---|
| **keyword rules** | **16/16** | 21/33, 63.6% |
| `qwen-3.8-27b` | 15/16 | **24/33, 72.7%** |
| `gpt-oss-120b` | 15/16 | 23/33, 69.7% |

**Recall is the metric, not accuracy.** Auto-replying to a lost bag or a disputed refund
manufactures the "they ignored me" review that is already a quarter of recent
complaints. Escalating something that did not need a person costs about thirty seconds.
The two errors do not cost the same, so one accuracy number is the wrong instrument.

**The models route better and the rules are safer**, and both models missed the same
holdout case with the same wrong label. A second model is the usual proposed check on
the first; these two came from different families and were wrong in the same direction.

---

## Run it

```bash
python collect_sector.py && python analyse_sector.py --json   # the sector study
python agent/build_eval_set.py
python agent/triage_agent.py --demo        # walk five reviews, every step printed
python agent/evals.py                      # the tuning score
python agent/evals.py --set holdout        # the unbiased score
python agent/fault_injection.py --json     # the silent failure rate
python agent/fault_summary.py              # pooled over three fault schedules
python make_visuals.py && python export_png.py   # every figure
```

The rules engine needs no API key and no network. For a model in the classifier's
place, set a key for Cerebras, Groq, OpenRouter or Anthropic and add
`--engine llm --llm-model qwen-3.8-27b`. Replies are cached under a hash of
(provider, model, prompt) in `data/llm_cache.json`, so a rescore costs nothing.

---

## What is deliberately not here

**The raw Apple feed responses**, in `data/appstore_raw/`. Each entry carries the
reviewer's display name and a link to their Apple profile, and publishing those would
attach named individuals to a public critique of named companies. The derived CSVs
carry review id, rating, date, version and text, and no identities at all.
`collect_appstore.py` regenerates the raw files locally in minutes.

**The job application that prompted the study.** The study is publishable; a CV and an
outreach plan are not, and a public repository is a different audience from one hiring
manager.

---

## Limits, stated before you find them

- **Public reviewers are not customers.** The delighted and the furious write; the
  satisfied majority does not. Nothing here estimates how common any failure is.
- **No order ID, city, facility or service line exists in any public review**, so no
  finding ties to a site, a route or a shift.
- **The complaint-mix finding is a hypothesis, not a result.** The classifier was built
  on one operator's vocabulary and applied unchanged to seven others, and it left
  **55.1%** of sector negatives uncategorised.
- **The labels are one coder's reading.** No second coder, no agreement statistic.
- **Three classifier patterns were added after seeing a failure**, so the tuning set is
  partly training data. The holdout column is the unbiased one.
- **A 30% fault rate is far above anything real.** It is set high to get a signal from
  60 reviews. The ranking of fault types is the durable result, not the rate.
- **Two models on two sets is a direction, not a magnitude.**
- Single analyst. Not peer reviewed.

---

## Corrections

Corrections are welcome and most welcome from anyone who runs one of these operations.
If your own numbers disagree with these, that is worth publishing.

**Mithun Cyriac** · [github.com/mithuncyriac](https://github.com/mithuncyriac)
