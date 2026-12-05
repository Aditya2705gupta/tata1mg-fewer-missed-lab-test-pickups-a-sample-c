# Tableau dashboard spec: slot risk for home sample collection

Aditya publishes this on Tableau Public from the extracts in this folder (written by `analysis.py`).
Synthetic data.

## Data source

- `scored_slots.csv`: one row per held-out booking (weeks 7–8, 3,277 rows) with tree `risk`, `baseline`,
  actual `status`/`fail` and a `reason`.
- `slot_heatmap.csv`: city × slot band fail rate over all 8 weeks (36 rows). No join needed; use it
  for the overview sheet.

## Calculated fields

- `Flagged` = `RANK_PERCENTILE(SUM([risk]))` computed along `booking_id`, partitioned by `city`,
  `slot_date` ≥ `1 - [Flag share]`, where `[Flag share]` is a parameter (float, 0.05–0.50, default 0.20).
- `Failures caught` = `SUM(IF [Flagged] AND [fail] = 1 THEN 1 END)` (as a table calc on the list sheet).

## Sheets

1. **Fail heatmap** (`slot_heatmap.csv`): square marks, Columns `slot_band`, Rows `city`, Colour
   `fail_pct` (sequential blue, one hue), Label `fail_pct`.
2. **Zone risk** (`scored_slots.csv`): square marks, Columns `slot_band`, Rows `zone`, Colour AVG(`risk`),
   Label AVG(`risk`) as %, Filters `city`, `slot_date`.
3. **Flag list**: text table, Rows `slot_band`, `zone`, `booking_id`, `phlebotomist_id`, `reason`,
   `status`; Filter `Flagged` = True; sort by `risk` descending.
4. **KPI**: four text tiles: slots, flagged, failures, failures caught.

## Dashboard layout (1200 × 800)

- Top row: `city` and `slot_date` filters (single value dropdowns) and the `Flag share` parameter slider.
- Under it: the KPI row; "failures caught" is the one number to read.
- Left two-thirds: Zone risk heatmap. Right third: Flag list.
- Second tab: Fail heatmap (all cities, all weeks) for the weekly review.

## Click steps

1. Connect → Text file → `scored_slots.csv`. Add `slot_heatmap.csv` as a second data source.
2. Create the `Flag share` parameter (Float, range 0.05–0.50, step 0.05, current 0.20); Show Parameter.
3. Create `Flagged` and `Failures caught` as above; set table calcs to compute along `booking_id`.
4. Build sheets 1–4 as listed; set colour on sheets 1–2 to Blue sequential, stepped 6.
5. New Dashboard 1200 × 800; drop the KPI sheet on top, Zone risk left, Flag list right.
6. Apply `city` and `slot_date` filters to all sheets using `scored_slots.csv`.
7. Add a second dashboard with the Fail heatmap. Publish to Tableau Public.

## Published link

Paste here after publishing.
