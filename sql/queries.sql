-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). helpers.py sets the search_path to this project's schema, so use bare table names.
-- A slot "fails" when the phlebotomist misses it or arrives more than 30 minutes late.

-- name: fail_rate_by_city
-- Purpose: the headline per city: missed, late and total fail rate.
SELECT city,
       COUNT(*) AS slots,
       ROUND(100.0 * AVG((status = 'missed')::int), 1) AS missed_pct,
       ROUND(100.0 * AVG((status = 'late')::int), 1) AS late_pct,
       ROUND(100.0 * AVG((status <> 'on_time')::int), 1) AS fail_pct
FROM bookings
GROUP BY city
ORDER BY fail_pct DESC;

-- name: slot_heatmap
-- Purpose: city x slot-band fail rate, the heatmap ops looks at first.
SELECT city, slot_band, COUNT(*) AS slots,
       ROUND(100.0 * AVG((status <> 'on_time')::int), 1) AS fail_pct
FROM bookings
GROUP BY city, slot_band
ORDER BY city, slot_band;

-- name: zone_rank
-- Purpose: rank zones inside each city by fail rate, to see where routes break.
WITH z AS (
  SELECT city, zone, COUNT(*) AS slots, ROUND(AVG(distance_km)::numeric, 1) AS avg_km,
         ROUND(100.0 * AVG((status <> 'on_time')::int), 1) AS fail_pct
  FROM bookings
  GROUP BY city, zone
)
SELECT city, zone, slots, avg_km, fail_pct,
       RANK() OVER (PARTITION BY city ORDER BY fail_pct DESC) AS rank_in_city
FROM z
ORDER BY city, rank_in_city;

-- name: route_load
-- Purpose: does stacking more stops in one 2-hour band on one phlebotomist drive failures?
SELECT LEAST(stops_in_band, 5) AS stops_in_band_capped, COUNT(*) AS slots,
       ROUND(100.0 * AVG((status = 'missed')::int), 1) AS missed_pct,
       ROUND(100.0 * AVG((status <> 'on_time')::int), 1) AS fail_pct
FROM bookings
GROUP BY 1
ORDER BY 1;

-- name: weekly_trend
-- Purpose: week-over-week fail rate with LAG, to see whether it is getting worse as volume grows.
WITH w AS (
  SELECT date_trunc('week', slot_date::date)::date AS week_start, COUNT(*) AS slots,
         ROUND(100.0 * AVG((status <> 'on_time')::int), 1) AS fail_pct
  FROM bookings
  GROUP BY 1
)
SELECT week_start, slots, fail_pct,
       fail_pct - LAG(fail_pct) OVER (ORDER BY week_start) AS change_pts
FROM w
ORDER BY week_start;

-- name: collection_funnel
-- Purpose: booked -> collected -> collected on time -> report within 24h, per city.
SELECT city,
       COUNT(*) AS booked,
       COUNT(*) FILTER (WHERE status <> 'missed') AS collected,
       COUNT(*) FILTER (WHERE status = 'on_time') AS on_time,
       COUNT(*) FILTER (WHERE status = 'on_time' AND report_hours <= 24) AS on_time_and_report_24h,
       ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'on_time' AND report_hours <= 24) / COUNT(*), 1) AS end_to_end_pct
FROM bookings
GROUP BY city
ORDER BY end_to_end_pct;

-- name: report_holds
-- Purpose: payment status vs report delay: the "report on hold" complaint.
SELECT payment_mode, payment_status, COUNT(*) AS collected,
       ROUND(AVG(report_hours)::numeric, 1) AS avg_report_hours,
       ROUND(100.0 * AVG((report_hours > 48)::int), 1) AS over_48h_pct
FROM bookings
WHERE status <> 'missed'
GROUP BY payment_mode, payment_status
ORDER BY avg_report_hours DESC;

-- name: phlebotomist_league
-- Purpose: join tenure, rank phlebotomists by fail rate in their city, with a running total of
-- failures so ops sees how few people account for most misses.
WITH p AS (
  SELECT b.city, b.phlebotomist_id, ph.tenure_months, COUNT(*) AS slots,
         SUM((b.status <> 'on_time')::int) AS fails,
         ROUND(100.0 * AVG((b.status <> 'on_time')::int), 1) AS fail_pct
  FROM bookings b
  JOIN phlebotomists ph USING (phlebotomist_id)
  GROUP BY b.city, b.phlebotomist_id, ph.tenure_months
)
SELECT city, phlebotomist_id, tenure_months, slots, fails, fail_pct,
       RANK() OVER (PARTITION BY city ORDER BY fail_pct DESC) AS rank_in_city,
       SUM(fails) OVER (PARTITION BY city ORDER BY fail_pct DESC, phlebotomist_id) AS running_fails
FROM p
ORDER BY city, rank_in_city;
