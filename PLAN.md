# Plan: fewer missed lab-test pickups

## Who uses it

The Tata 1mg Labs city operations lead, the evening before collection day, and the eDiagnostics Growth
analyst who owns city-level dashboards (RESEARCH.md: Business Analyst / Program Manager posting,
eDiagnostics Growth, Tata 1mg Labs).

## The one question

**Which of tomorrow's home-collection slots are most likely to be missed or run late, so ops can act
before a fasting patient is left waiting?**

## Data model (synthetic, fixed seed)

Shaped to RESEARCH.md: 19 NABL labs serving 70 cities, diagnostics ₹600 crore+ ARR growing >40%, home
collection as the default diagnostics journey. Six cities, eight weeks.

- `phlebotomists.csv`: phlebotomist_id, city, zone, tenure_months
- `bookings.csv`: booking_id, slot_date, weekday, slot_band (six 2-hour bands, 06–08 to 16–18), city,
  zone, distance_km, phlebotomist_id, stops_in_band (bookings on that phlebotomist's route in the same
  band), lead_time_hours, fasting_test, payment_mode, payment_status, test_value_inr, status
  (on_time / late / missed), delay_min, report_hours

A slot "fails" for the patient if it is missed or the phlebotomist is more than 30 minutes late.

## Analysis

- **SQL (Neon, 8 queries):** fail rate by city; city × slot-band heatmap; zones ranked inside each city
  (RANK); route load vs fail rate; week-over-week trend (LAG); booking → collection → on-time →
  report-on-time funnel; payment status vs report holds; phlebotomist league with running totals.
- **Python:** `analysis.py` runs the queries, trains the model, sizes the cost, writes charts, the
  Tableau extracts and `app/data.js`.
- **Model:** decision tree (depth 4) on booking features known the evening before. Train on weeks 1–6,
  test on weeks 7–8. Baseline: rank slots by the historical city × slot-band fail rate (what a plain
  heatmap would tell you). Metric: share of failed slots caught in the top 20% riskiest (top quintile).
- **Business:** cost per failed slot (phlebotomist time + rebooking contact + revenue lost when the
  patient does not rebook) and revenue protected per 100 slots if flagged slots get a proactive fix.
  All assumptions in one dict in `analysis.py`.

## Prototype screen

One screen: pick a city and a day from the test weeks, set how many slots to flag (top N%). It shows a
zone × slot-band risk heatmap, the flagged bookings with the reason for each, and how many of that
day's actual failures the flag would have caught. "Copy call list" copies the flagged bookings.

## Test scenarios (differ from the main data)

1. **Overloaded route:** the same booking with 6 stops in its band, a new phlebotomist and a long
   distance must score higher risk than with 2 stops, a veteran and a short distance.
2. **A clean day:** a day with zero failures must give a capture rate of 0, not a crash or NaN.
3. **Cost check by hand:** a hand-built 100-slot case with known fail rate and capture gives the exact
   rupee figures the cost function returns.

## Headline number

Fail (missed or >30 min late) slot rate, and the share of failures the tree catches in its top-risk
quintile vs the heatmap baseline.
