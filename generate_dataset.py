"""Synthetic home sample-collection bookings for a Tata 1mg Labs-style operation. Fixed seed.

SYNTHETIC DATA. Shaped to public facts in RESEARCH.md, not to real company numbers:
- 19 NABL labs serving 70 cities; diagnostics ₹600 crore+ ARR growing >40%
  (PTI via Rediff Money: https://money.rediff.com/news/market/tata-1mg-achieves-ebitda-positivity/47791720260527)
- Journey: pick a test -> choose a home-collection slot -> phlebotomist collects at home -> report in app
  (CashKaro: https://cashkaro.com/stores/1mg-coupons)
- Reviews describe phlebotomists not showing up for booked slots and reports put on hold over
  payment-status confusion (App Store: https://apps.apple.com/in/app/554578419?see-all=reviews&platform=iphone)
We model 6 of the 70 cities over 8 weeks. Every rate below is an assumption chosen to make the
patterns visible, not a measured figure.
"""
import csv
import math
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATA = Path(__file__).parent / "data"
START = date(2026, 9, 7)  # a Monday
DAYS = 56
CITIES = {"Delhi": 46, "Gurugram": 30, "Bengaluru": 44, "Mumbai": 42, "Hyderabad": 32, "Pune": 26}  # bookings/day
CITY_EFFECT = {"Delhi": 0.25, "Gurugram": 0.0, "Bengaluru": 0.2, "Mumbai": 0.1, "Hyderabad": -0.1, "Pune": -0.2}
ZONES = {"Central": 4, "North": 7, "South": 8, "East": 9, "West": 10, "Outer": 17}  # typical km from lab
BANDS = ["06-08", "08-10", "10-12", "12-14", "14-16", "16-18"]
BAND_WEIGHT = [0.30, 0.27, 0.15, 0.10, 0.09, 0.09]  # fasting tests crowd the early bands
BAND_EFFECT = [0.55, 0.3, 0.0, -0.1, -0.1, 0.05]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _write(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def generate() -> Path:
    rng = random.Random(SEED)
    DATA.mkdir(exist_ok=True)

    phlebs, by_zone = [], {}
    for city in CITIES:
        for zone in ZONES:
            for _ in range(2):
                pid = f"PH{len(phlebs) + 1:03d}"
                tenure = rng.choice([1, 2, 2, 4, 6, 9, 12, 18, 24, 36])
                phlebs.append([pid, city, zone, tenure])
                by_zone.setdefault((city, zone), []).append((pid, tenure))

    rows = []
    for d in range(DAYS):
        day = START + timedelta(days=d)
        wd = day.weekday()
        growth = 1 + 0.4 * d / 365  # >40% yearly growth, spread over the 8 weeks
        for city, base in CITIES.items():
            n = max(5, round(rng.gauss(base * growth * (1.15 if wd == 6 else 1.0), base * 0.12)))
            day_rows = []
            for _ in range(n):
                zone = rng.choices(list(ZONES), weights=[3, 4, 4, 4, 4, 3])[0]
                band = rng.choices(range(6), weights=BAND_WEIGHT)[0]
                pid, tenure = rng.choice(by_zone[(city, zone)])
                lead = round(rng.choice([rng.uniform(2, 12), rng.uniform(12, 72), rng.uniform(12, 72)]), 1)
                fasting = band <= 1 and rng.random() < 0.8 or rng.random() < 0.15
                dist = round(max(1.0, rng.gauss(ZONES[zone], 2.5)), 1)
                prepaid = rng.random() < 0.7
                pay_status = ("pending_sync" if rng.random() < 0.06 else "paid") if prepaid else "collect_at_home"
                value = rng.choice([399, 499, 699, 899, 1199, 1499, 1999, 2499])
                day_rows.append([day, wd, band, city, zone, dist, pid, tenure, lead, fasting, prepaid, pay_status, value])

            load = Counter((r[6], r[2]) for r in day_rows)  # stops on that phlebotomist's route in that band
            for r in day_rows:
                day, wd, band, city, zone, dist, pid, tenure, lead, fasting, prepaid, pay_status, value = r
                stops = load[(pid, band)]
                z = (-2.9 + CITY_EFFECT[city] + BAND_EFFECT[band] + 0.42 * max(0, stops - 2)
                     + 0.07 * max(0, dist - 8) + (0.6 if tenure <= 2 else 0) + (0.45 if lead < 12 else 0)
                     + (0.3 if wd == 6 else 0))
                p_fail = 1 / (1 + math.exp(-z))
                u = rng.random()
                if u < p_fail * 0.4:
                    status, delay = "missed", ""
                elif u < p_fail:
                    status, delay = "late", rng.randint(31, 150)
                else:
                    status, delay = "on_time", rng.randint(-15, 30)
                if status == "missed":
                    report = ""
                else:
                    report = round(rng.uniform(14, 30) + (rng.uniform(24, 60) if pay_status == "pending_sync" else 0), 1)
                rows.append([len(rows) + 1, day.isoformat(), WEEKDAYS[wd], BANDS[band], city, zone, dist, pid, stops,
                             lead, int(fasting), "prepaid" if prepaid else "pay_on_collection", pay_status, value,
                             status, delay, report])

    _write(DATA / "phlebotomists.csv", ["phlebotomist_id", "city", "zone", "tenure_months"], phlebs)
    out = DATA / "bookings.csv"
    _write(out, ["booking_id", "slot_date", "weekday", "slot_band", "city", "zone", "distance_km", "phlebotomist_id",
                 "stops_in_band", "lead_time_hours", "fasting_test", "payment_mode", "payment_status",
                 "test_value_inr", "status", "delay_min", "report_hours"], rows)
    return out


if __name__ == "__main__":
    print(f"wrote {generate()}")
