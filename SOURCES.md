# Sources

Every figure used in `02-teardown.md`, `capacity_model.py` and the as-is map.
Collected **24 November 2026**, with two corrections made **25 November 2026** (noted below).

Nothing here is internal Washmen data. Everything is a public endpoint or a public page,
and all of it is reachable by anyone without an account.

The table is split deliberately. **Primary** means I called that endpoint myself and the
response is on disk in `data/`. **Secondary** means it came from a search-result summary
that I did not open and read in full — weaker, and labelled as such wherever it is used.

---

## A. Primary — called directly, response saved

| # | What | Source | Figures taken | Saved to |
|---|---|---|---|---|
| A1 | iOS written reviews | `https://itunes.apple.com/{cc}/rss/customerreviews/page={1..10}/id=1037965236/sortby=mostrecent/json`, 15 country stores | 398 unique reviews, Oct 2015 – Aug 2026, each with rating, version, date, title, body | `data/appstore_raw/*.json`, `data/appstore_reviews.csv` |
| A2 | iOS app record | `https://itunes.apple.com/lookup?id=1037965236&country=ae` | avg rating **4.64632**, **5,440** ratings; version 7.3.6; first released 2015-10-30; current version 2026-10-14; seller "Washmen FZ LLC"; listing text (see A3) | `data/itunes_lookup.json` |
| A3 | Washmen's own listing copy | description field inside A2 | "Our **45,000 ft²** facility is the biggest in UAE" (**singular**); "Same-day pickup – **as quick as 30 minutes**"; Wash & Fold **AED 75/bag** fixed; HomeCare **AED 85/bag**, up to 15 items; Clean & Press priced **per item**; colour-coded bag system | `data/itunes_lookup.json` |
| A4 | Android written reviews | `google-play-scraper` (open source) against `com.getwashmen.app`, store `ae`, languages en + ar, sort NEWEST | 350 reviews with rating, date, body, **app version**, **developer reply + reply date** | `data/play_reviews.csv` |
| A5 | Android app record | `google-play-scraper` `app()` on the same package | score **3.79**, **970** ratings, histogram **[241, 29, 29, 58, 610]** (1★…5★), 100,000+ installs, version 7.3.6, updated 2026-10-14, developer "Washmen Laundry LLC" | run output |
| A6 | Google Business Profile, Washmen | Apify `compass/crawler-google-places`, search "Washmen laundry Dubai" | title **"Washmen™ – 25/Mins Home Pickup!"**; **4.7** from **3,327** reviews; distribution 1★ **171**, 2★ 23, 3★ 32, 4★ 143, 5★ **2,958**; hours **06:45–21:45, 7 days**; address The Meadows Souk, Springs 2, inside Spinneys; review tags incl. "punctuality" ×78, "responsive staff" ×28 | Apify dataset `9iGWQP1b17hp1oAhd` |
| A7 | Google Business Profile, The Finery | same run, search "The Finery Bluewaters Dubai" | **4.8** from **179** reviews; 1★ 8, 2★ 0, 3★ 0, 4★ 4, 5★ **167**; hours 08:00–22:00, 7 days; Bluewaters Residences, Building 8 | same dataset |
| A8 | Washmen's ATS | `https://api.lever.co/v0/postings/Washmen?mode=json` | HTTP **200**, body **`[]`** — the Lever account exists and currently publishes **zero** roles. Lowercase `washmen` returns 404 "Document not found"; `jobs.lever.co/washmen` serves a 404 page; cached Lever job URLs from search results also 404. | re-checked 2026-11-25 |
| A9 | The job advert | the Operations Associate posting text, as supplied | 4 facilities, **50,000+ sq ft**, **100 vans**, **600+** people, reports to the Operations Director, LinkedIn job 4492480877 | — |

## B. Secondary — from search-result summaries, not read in full

Treat these as weaker. Each is flagged at the point of use.

| # | What | Figure | Why it is weak |
|---|---|---|---|
| B1 | Zawya, 2017 | ~**3,000 items/day** | **Nine years old.** Used only as a floor to sanity-check the capacity estimate, never as a current figure. |
| B2 | The Finery press coverage | AED 10,000 insurance per item; seven-step process; 3–4 day turnaround; Bluewaters flagship | Not opened; consistent across two outlets but unverified by me. Not used for any number in the teardown. |
| B3 | Careem help pages | Washmen bookable inside Careem; service area Dubai and Abu Dhabi | Channel context only. No number depends on it. |
| B4 | Ziina help page | Ziina Violet cashback covers Washmen but **excludes** The Finery | Context for the two-brand point. No number depends on it. |

---

## C. Two corrections made on 25 November 2026

Recorded because both would have put a wrong number in front of a hiring manager.

1. **Service window.** `capacity_model.py` originally used a 14.5-hour window (09:00–23:30)
   attributed to the App Store listing. I went back to the listing text: **it states no
   operating hours at all.** The figure had come from a search-result summary. Replaced with
   **15.0 hours (06:45–21:45)** from the Google Business Profile (A6), which is primary.
   Effect: the point estimate moved from ~1,692 to **1,750** orders/day.

2. **Facility footprint.** The job advert says four facilities totalling 50,000+ sq ft (A9).
   Washmen's own App Store listing says "our 45,000 ft² facility", **singular** (A3). Both are
   Washmen's own public statements and they disagree. The model keeps the advert's 50,000 and
   the disagreement is reported rather than resolved, because it cannot be resolved from outside.

## D. A collection bug worth stating

The first run of `collect_appstore.py` returned **zero** reviews for the **UAE** store and I
nearly took that at face value. Apple's feed intermittently answers **HTTP 200 with a valid but
empty feed**, and the collector treated that as "this store has no more pages" and moved on.
Re-requesting the identical URL by hand returned 50 reviews.

`fetch_page()` now retries an empty feed up to four times with backoff and only believes a
repeated empty. The fix took the dataset from 176 to **398** reviews and recovered the entire
home market — 222 of the 398 are UAE. Every conclusion about Washmen's home market would
otherwise have rested on reviewers in the US and UK.

Raw responses for every country and page are kept in `data/appstore_raw/` so the run can be
audited rather than taken on trust.

---

## E. What no public source contains

Stated so the limits of the whole exercise are explicit:

- **No order id, city, building, facility or service line** appears in any public review. No
  finding can be tied to a site, a route, a shift or a driver.
- **No volume, revenue, cost or headcount split.** Everything in `capacity_model.py` is
  inferred from vans, hours and stops.
- **Washmen and The Finery share one app listing**, so the two businesses cannot be separated
  in the review data except where a reviewer names one — and only 2 of 748 do.
- **Reviewers are not customers.** They are a self-selected minority, and the people who tap a
  star and the people who write a paragraph behave like different populations (see the teardown).

## F. Reproducing this

```
pip install google-play-scraper
python collect_appstore.py     # public Apple RSS, no key
python collect_play.py         # public Play endpoint, no key
python analyse.py --json
python capacity_model.py
python make_bpmn.py
```

A6 and A7 (Google Business Profiles) were collected through Apify and are the only part that
used a paid tool. The figures are visible to anyone on the Google Maps listings themselves.
