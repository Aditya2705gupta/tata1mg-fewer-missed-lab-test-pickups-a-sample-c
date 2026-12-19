# Fewer missed lab-test pickups: flag tomorrow's riskiest home-collection slots

An independent project on **Tata1mg**, built with public information by Aditya Gupta, B.Tech, NSUT.
It is not affiliated with or endorsed by Tata1mg.

**Live prototype:** https://tata1mg-fewer-missed-lab-test-picku.vercel.app  ·  **Report:** [report/report.pdf](report/report.pdf)

> Synthetic data, generated to match public facts. Findings are illustrative, not the company's real numbers.

## Problem

Diagnostics is Tata 1mg's fastest-growing line: it grew more than 40% to cross ₹600 crore ARR, from 19
NABL-accredited labs serving 70 cities ([PTI via Rediff Money](https://money.rediff.com/news/market/tata-1mg-achieves-ebitda-positivity/47791720260527)).
The journey is: pick a test, choose a home-collection slot, a phlebotomist collects the sample at home,
the report arrives in the app ([CashKaro](https://cashkaro.com/stores/1mg-coupons)). App Store reviews
describe the step that breaks: phlebotomists not showing up for a booked slot, and reports put "on hold"
over payment-status confusion even after in-app payment ([App Store reviews](https://apps.apple.com/in/app/554578419?see-all=reviews&platform=iphone)).

Ops finds out a slot failed when the patient complains. This project asks whether it can know the
evening before.

## The customer

A patient booked a fasting blood test for the 06:00–08:00 slot and paid in the app.

1. Books the test the night before and stops eating.
2. Wakes early and waits at home. Cannot eat, cannot leave for work.
3. 08:00 passes. Nobody has come. Chat support is the only channel: "Nowhere to call. Only chats"
   ([Google Play review via AppBrain](https://www.appbrain.com/app/tata-1mg-online-healthcare-app/com.aranoah.healthkart.plus)).
4. Either reschedules and fasts again tomorrow, or gives up on the test.

> "No one came to collect samples!" (App Store review of a paid, pre-booked home collection,
> [App Store](https://apps.apple.com/in/app/554578419?see-all=reviews&platform=iphone))

Where it hurts most: the early bands. In this data 61.4% of failed slots were fasting tests, so the
patient pays for the miss with a skipped breakfast, not only a lost hour.

## Product thinking

- **Why this first:** diagnostics is the growth engine, and a missed slot wastes a fasting patient's
  morning and a phlebotomist's route at the same time. It is fixable with data ops already has at
  booking time: who is assigned, how many stops they have in that band, how far the address is.
- **Success metric:** failed-slot rate (missed or more than 30 minutes late) by city and slot band.
- **Guardrail:** phlebotomist utilisation (slots per phlebotomist-hour). Buffer phlebotomists protect
  patients but cost utilisation, so the fix must not push it down more than the misses it saves.
- **Smallest version worth shipping:** one city, one evening list: the riskiest 20% of tomorrow's
  slots with a reason each, so the city lead can rebalance routes or call patients before 22:00.
- **Trade-off:** I flag a fixed share of slots (top 20%) instead of a risk threshold. A fixed share
  gives ops a list size they can actually work through every evening; the cost is that a quiet day
  still gets a full list.
- **Next test:** shadow mode for two weeks in one city: score every slot, take no action, then check
  whether the flagged 20% really holds about a third of failures before changing any route.

## Business questions

1. What share of home-collection slots fail, and where (city, slot band, zone)?
2. What drives failures: route load, phlebotomist tenure, distance, late booking?
3. Can a simple model flag next-day slots better than the heatmap ops would build anyway?
4. What does a failed slot cost, and what is a flag-and-fix routine worth per 100 slots?
5. Is the "report on hold" complaint tied to payment status?

## Findings

![Failed slots by city and slot band](report/heatmap.png)

1. **14.7% of 12,828 slots failed**: 5.9% missed outright and 8.8% more than 30 minutes late. Delhi is
   worst at 18.7%, Pune best at 11.0%. The weekly rate stayed between 13.6% and 15.4% over the 8 weeks,
   so this is a steady leak, not a spike.
2. **The morning rush is where it breaks.** The 06–08 and 08–10 bands hold 56.5% of slots and fail at
   17.5%, against 11.0% for the rest of the day. Delhi and Bengaluru 06–08 are the worst cells at 22.0%.
3. **Route load is the biggest lever.** Slots where the phlebotomist has 3 or more stops in the same
   2-hour band are 16.3% of slots but fail at 24.3%, against 12.8% for 1–2 stops. At 5 or more stops,
   38.9% fail.
4. **New phlebotomists carry half the failures.** Phlebotomists with 2 months' tenure or less serve 33.3%
   of slots but account for 47.8% of failures (21.1% fail rate vs 11.5%).
5. **The tree beats the heatmap, modestly.** On the 3,277 held-out slots (weeks 7–8), flagging the top
   20% by tree risk catches 35.3% of failures. Ranking by the historical city × band rate (the heatmap)
   catches 27.8%; random picking catches 20%. One flagged slot in four (26.4%) really fails, against a
   15.0% base rate. AUC 0.627 vs 0.586: useful for ordering a call list, not for promising patients.
6. **A failed slot costs about ₹543**: ₹180 of phlebotomist time and rebooking contact, plus ₹363 of
   expected revenue lost when 30% of patients don't rebook a ₹1,211 average test. That is ₹8,122 per
   100 slots. If ops fixes half of the flagged failures, the routine saves 2.6 failures per 100 slots:
   ₹959 of revenue protected and ₹475 of ops cost saved per 100 slots. (Assumptions below.)
7. **"Report on hold" is a payment-sync problem.** 6.1% of prepaid bookings sit in a pending-sync
   status; their reports take 64.3 hours on average (91.6% over 48 hours) against 22.0 hours for
   everyone else.

![Failures caught vs slots flagged](report/capture.png)

**Cost assumptions** (illustrative, in `analysis.py`): phlebotomist ₹180/hour, 40 minutes lost per failed
slot, ₹60 per rebooking contact, 30% of failed patients don't rebook, ops fixes 50% of flagged failures.

## Recommendations

1. **Cap stops per 2-hour band at 2 in the 06–10 window.** Owner: Tata 1mg Labs city operations. 3+
   stops fail at nearly twice the rate of 1–2. Test: A/B by zone in one city for 4 weeks; success is a
   lower failed-slot rate with phlebotomist utilisation within 5% of control.
2. **Run the evening flag list.** Owner: eDiagnostics Growth analyst (builds and owns the list), city
   lead (acts on it). Each evening, take the top 20% risk slots and either move them to a less loaded
   route or call the patient to confirm or reschedule before they start fasting. Test: two weeks of
   shadow mode, then A/B by day.
3. **Pair new phlebotomists with lighter early routes.** Owner: city operations. Tenure ≤2 months
   doubles the fail rate. Test: give new joiners at most 2 stops per early band for their first month
   and compare against the previous cohort.
4. **Auto-reconcile pending-sync payments before the report is released.** Owner: payments and
   diagnostics product. Test: measure the share of reports over 48 hours for prepaid bookings before
   and after.

## SQL queries

All in [sql/queries.sql](sql/queries.sql), run on Neon Postgres by `helpers.py`.

| Query | Purpose | Rows |
|---|---|---|
| `fail_rate_by_city` | Missed, late and total fail rate per city | 6 |
| `slot_heatmap` | City × slot-band fail rate (the heatmap) | 36 |
| `zone_rank` | Zones ranked inside each city by fail rate (`RANK`) | 36 |
| `route_load` | Stops in the same band vs fail rate | 5 |
| `weekly_trend` | Week-over-week fail rate with `LAG` | 8 |
| `collection_funnel` | Booked → collected → on time → report within 24h, per city (`FILTER`) | 6 |
| `report_holds` | Payment status vs report delay | 3 |
| `phlebotomist_league` | Join with tenure, rank per city, running total of failures | 72 |

## Model

`analysis.py` trains a decision tree (depth 4, at least 80 slots per leaf) on features known the evening
before: slot band, stops in that band on the route, distance, phlebotomist tenure, booking lead time,
Sunday, fasting test. Train: weeks 1–6 (9,551 slots). Test: weeks 7–8 (3,277 slots). Baseline: the
historical city × band fail rate. Tenure and stops in band carry 69% of the tree's importance. The
full tree is in [model/tree.txt](model/tree.txt) and every metric in [model/metrics.json](model/metrics.json).

## Tableau

[tableau/dashboard_spec.md](tableau/dashboard_spec.md) has the sheets, layout and click steps, using
`tableau/scored_slots.csv` and `tableau/slot_heatmap.csv`. Until it is published on Tableau Public, the
heatmap above is the static version.

## Walkthrough

The page opens with a Today / Fix flowchart and a switch between the customer view (first) and the
Tata 1mg team view. "Guide me" in the header walks through every step below.

1. **Customer view, with the evening list.** You are the patient of a real booking from the held-out
   weeks: the riskiest Delhi 06–08 slot that actually failed. Tap "Move clock": at 9 PM the evening
   list flags the slot with its risk and reason, and the app tells you your phlebotomist changed.
   Tap "Keep 06:00–08:00 slot", then move the clock to the morning: the sample is collected.
2. **Customer view, today's app.** Tap "Today's app" and move the clock again: nothing warns you, the
   slot passes and the only way out is chat.
3. **Team view.** Flip the switch. Pick a city and a collection day; the numbers row shows slots
   booked, slots flagged, how many really failed, and how many of those the flag caught. The heatmap
   shows average risk per zone and slot band.
4. Move "Flag riskiest" from 20% to 40%: the list grows and the caught count rises.
5. Each flagged row says why (stops in band, new phlebotomist, distance, late booking, 06–08 rush) and
   what actually happened. "Copy call list" copies the list as CSV for the city lead. "Check the
   numbers" links to the SQL lines and the CSV files behind them.

## Tested with

`pytest` (7 tests) runs the three scenarios from [PLAN.md](PLAN.md) plus the data and SQL checks:

1. **Overloaded route:** a 06–08 booking with 6 stops, a 1-month phlebotomist and 18 km scores more
   than twice the risk of the same booking with 2 stops, a 2-year phlebotomist and 5 km. Passes.
2. **A clean day:** a 40-slot day with zero failures gives a capture rate of 0 instead of an error.
   Passes.
3. **Cost by hand:** 100 slots, 10% fail, 40% caught, ₹1,000 test gives ₹180 ops cost per failure,
   ₹4,800 per 100 slots and ₹600 protected, matching a hand calculation. Passes.

Also: the data reproduces byte for byte, all 8 queries return rows on Neon, and the tree beats both the
heatmap baseline and random on the held-out weeks.

## How I used AI

Claude (Claude Code) wrote the first drafts of the data generator, SQL, model script, prototype and this
README from my plan. I checked by hand: every number here against `model/metrics.json` and the SQL
output, the cost formula against a hand calculation (now a test), and that the train/test split is by
date so the model never sees the weeks it is scored on. One correction: the printed tree
([model/tree.txt](model/tree.txt)) predicts "no fail" in almost every leaf, because only 15% of slots
fail. Judging it by its yes/no predictions would make it look useless, so the list ranks slots by the
tree's fail probability and the metric is "share of failures in the top 20%", not accuracy.

## Decisions

- **Fail = missed or more than 30 minutes late.** For a fasting patient a 2-hour wait past the slot is
  nearly as bad as a no-show. Missed and late are still reported separately.
- **Six cities, eight weeks.** Enough to show city and slot patterns without pretending to model all
  70 cities.
- **Top 20% (quintile) as the flag size**, as the idea specified; the prototype slider lets ops try 5–50%.
- **Decision tree over a more accurate model.** A depth-4 tree can be read by an ops lead; the reasons
  shown in the list are simple rules on the same features.
- **The Hub record passed with the prompt named a different project** (specialty-therapy drop-out). I
  built the project the prompt text and this folder describe: missed lab-test pickups.
- **The "AI-assisted phlebotomist day-plan view"** from the idea was left out to keep one screen doing
  one job; the flag list is the day plan's first step.

## Limitations

- Synthetic data: the patterns were built into the generator, so the model finding "stops in band" is
  partly by design. Real numbers will differ.
- Stops in band is measured on the final route; in practice a few same-day bookings arrive after the
  evening run and would need to be scored as they come in.
- Cost figures rest on assumptions (phlebotomist cost, rebooking rate, fix rate), not company data.
- AUC of 0.63 is modest: the list is for prioritising calls, not for telling a patient their slot will fail.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works).

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed)
python analysis.py              # loads Postgres, runs every query, trains the tree, writes charts and app/data.js
python -m pytest -q
```
