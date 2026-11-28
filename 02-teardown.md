# Washmen & The Finery: what the public record says about the operation

Mithun Cyriac · 25 November 2026 · built from public sources only · full provenance in `SOURCES.md`

**What this is.** 748 written reviews from the App Store and Google Play, Oct 2015 to Aug 2026,
pooled and coded against failure-mode dictionaries; both Google Business Profiles; and a
van-hours capacity model built from the numbers in your own job advert.

**What it is not.** I have no internal data. No order id, city, facility or service line exists
in any public review, so nothing below can be tied to a site, a route or a shift. Reviewers are
a self-selected minority, not a sample of customers. Several of these findings will have an
ordinary internal explanation that I cannot see from outside — **that is the point of bringing
them rather than asserting them.** I have marked where I think I am most likely to be wrong.

Before trusting any of the category numbers I checked the dictionary itself: 1-star reviews
carry at least one failure code **80.1%** of the time against **35.2%** for 5-star reviews, a
**2.28×** separation. If that gap had been small the coding would have been noise and nothing
here would be worth reading.

---

## 1. Something changed in 2024, and it was a step, not a drift

Mean rating of **written** reviews, by year:

| 2019 | 2020 | 2021 | 2022 | 2023 | **2024** | **2025** | **2026** |
|---|---|---|---|---|---|---|---|
| 2.99 | 3.00 | 3.75 | 3.05 | 3.14 | **1.53** | **2.00** | **2.00** |

The 1-star share of written reviews went from **38.9%** in 2023 to **82.4%** in 2024 and has not
returned. Nine years of readings between 2.94 and 3.75, then a floor.

**Where I may be wrong:** written-review volume also collapsed — 209 in 2019, 34 in 2024, 18 in
2026. A plausible innocent explanation is that in-app prompting began routing satisfied
customers to a star tap and left the writing to the angry. That would produce exactly this
pattern with no change on the ground. The internal test is simple and you already have it: did
rating-prompt behaviour change in 2024?

## 2. Billing is the only complaint that is growing

Share of negative (1–2 star) reviews, 2019–23 against 2024–26:

| Category | Early | Recent | Change |
|---|---|---|---|
| **Billing or price** | 24.6% | **33.8%** | **+9.2 pp** |
| Late or no-show | 17.1% | 17.6% | +0.5 pp |
| Damaged | 22.1% | 16.2% | −5.9 pp |
| Missing or lost | 16.6% | 7.4% | −9.2 pp |
| App or tech | 10.1% | 1.5% | −8.6 pp |
| Support unresponsive | 32.2% | 26.5% | −5.7 pp |

Every operational failure mode fell. Plant quality improved on this evidence — missing items and
app faults roughly halved. **Billing rose, and is now the largest single category.**

**A mechanism worth testing.** Your own App Store listing prices Wash & Fold at a fixed
**AED 75 per bag** and HomeCare at **AED 85 per bag up to 15 items**, while Clean & Press is
priced **per item**. A customer sorting their own laundry into colour-coded bags is being asked
to make the pricing decision at their own front door, unsupervised, with no scale and no price
list in hand. That boundary — what went in which bag, and what got reclassified at the plant —
is exactly where I would expect disputes to cluster, and it is the one thing on this list that
is a *pricing design* problem rather than an execution problem.

**Where I may be wrong:** price complaints also rise when prices rise. If you repriced in 2024,
this is a cost story, not a design story, and the two are indistinguishable from outside.

## 3. Almost nobody answers the complaints

Of 350 Google Play reviews, **12 received any developer reply — 3.4%**. Of the 132 negative ones,
**4 were answered — 3.0%**.

This is the cheapest thing on the page. Each of those reviews is a named, dated, public failure
report with a free-text root cause already written by the customer, and the loop is open. It is
also the one finding with no innocent explanation I can construct: whatever is happening inside,
the public complaint stream is not being read back.

## 4. Four public surfaces, two different companies

| Surface | Rating | n | 1-star |
|---|---|---|---|
| Google Maps — The Finery | **4.8** | 179 | 4.5% |
| Google Maps — Washmen | **4.7** | 3,327 | 5.1% |
| App Store | **4.65** | 5,440 ratings | — |
| **Google Play** | **3.79** | 970 ratings | **24.8%** |

Three surfaces agree at 4.65–4.8. **Android sits 0.86 stars below iOS for the same service.**

Two readings, and I cannot separate them from outside. Either Android customers genuinely get a
worse experience — different app build, different customer mix, different buildings — or Android
is simply the one surface where nobody is managing the review flow. Google Maps at 4.7 across
3,327 reviews does not happen by accident; it is what an actively worked review surface looks
like. **Google Play looks like the control group**, and the control group is a full star lower.

The written reviews are a third population again, and harsher than both. Star-tappers and
paragraph-writers are not the same people and should not be read as one number.

**And The Finery is almost invisible in the app.** Only **2 of the 748** pooled reviews name it,
yet it shares a single app listing with Washmen. On its own ground — the Bluewaters store's
Google profile — it is the best-rated surface you have: **4.8 from 179 reviews, with zero 2-star
and zero 3-star ratings.** A premium garment-care brand is therefore inheriting a volume laundry's
written-complaint stream on the one surface where a prospective Finery customer would look it up,
and getting no credit there for its own record. Whether that is worth a separate listing is a
commercial call well above this role — but it is cheap to measure and nobody appears to have.

## 5. The fleet is the constraint, and the promise prices it

From your advert — 100 vans, 600+ staff — and 06:45–21:45 opening hours from your Google profile:

- Point estimate: **~1,750 orders a day** (70% van utilisation, 18 min/stop, 2 stops per order).
- Plausible range: **990 to 3,187**. The spread is 3.2×, and almost all of it comes from
  **minutes per stop**, not from utilisation.
- At the midpoint, **two minutes per stop is worth about 197 orders a day — roughly 11%.**

Your Google listing is titled "**25/Mins Home Pickup!**" and your App Store listing promises
"as quick as **30 minutes**". A tight pickup promise is a route-density tax: stops that must
each be served within 25 minutes of the tap cannot be batched. That promise is a marketing
decision with a direct, large and probably unowned effect on cost per order.

**What would make this wrong by more than its own error bars:** pickup and delivery routinely
combined into one stop (which roughly doubles the estimate); significant B2B or hotel volume
moving in bulk; or lockers and concierge drop-off carrying consumer volume no van ever sees.

Two of your own public statements also disagree on the plant: the advert says four facilities
totalling 50,000+ sq ft, the App Store listing says "our 45,000 ft² facility", singular.

## 6. The map

`artefacts/washmen-order-journey-as-is.svg` — the as-is order journey across Customer, Fleet,
Plant and Support, with each failure point marked by its share of recent negative reviews and
its change against the earlier window. Solid red is rising, outlined is falling. It is generated
from the analysis output, so the diagram cannot drift from the data behind it.

---

## The two questions I would ask in week one

**1. Does your refund and credit data show billing disputes clustering at the bag boundary?**
Billing is the only complaint category growing, and your pricing asks the customer to sort
fixed-price bags against per-item work at their own front door. I can see the complaint. I
cannot see the till, the reclassification rate at the plant, or whether you repriced in 2024 —
and any one of those settles it.

**2. Which pickup promise do you actually run to, 25 minutes or 30 — and does anyone own what a
two-minute change in doorstep time is worth?** My outside estimate is about 197 orders a day,
around 11% of base, and the whole capacity range turns on that one number rather than on
anything about the plant. If that is the right order of magnitude, it is the largest lever in
the business that is currently a marketing line rather than an operating target.
