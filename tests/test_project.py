import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from generate_dataset import generate  # noqa: E402
from helpers import load, queries, run  # noqa: E402


def test_data_reproduces():
    assert generate().read_text() == generate().read_text()


def test_queries_are_named():
    assert queries(), "sql/queries.sql has no '-- name:' queries"


@pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (Path(__file__).parent.parent / ".env").exists(),
                    reason="needs DATABASE_URL (Neon)")
def test_every_query_runs_on_neon():
    generate()
    load()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"


# --- Scenarios from PLAN.md (they differ from the main data) ---
import pandas as pd  # noqa: E402

from analysis import ASSUME, FEATURES, capture, cost, prepare, train  # noqa: E402

ROOT = Path(__file__).parent.parent


def _model():
    generate()
    df = prepare(pd.read_csv(ROOT / "data" / "bookings.csv"), pd.read_csv(ROOT / "data" / "phlebotomists.csv"))
    return train(df)


def test_overloaded_route_scores_higher():
    tree, _, _ = _model()
    calm = dict(band_idx=2, stops_in_band=2, distance_km=5.0, tenure_months=24, lead_time_hours=36, is_sunday=0, fasting_test=0)
    rush = dict(calm, band_idx=0, stops_in_band=6, distance_km=18.0, tenure_months=1, lead_time_hours=4)
    p = tree.predict_proba(pd.DataFrame([calm, rush])[FEATURES])[:, 1]
    assert p[1] > p[0] * 2


def test_clean_day_capture_is_zero():
    day = pd.DataFrame({"fail": [0] * 40, "risk": [i / 40 for i in range(40)]})
    assert capture(day, "risk") == 0.0


def test_cost_matches_hand_calculation():
    # 100 slots, 10% fail, model catches 40%, ₹1,000 average test.
    c = cost(0.10, 0.40, 1000, ASSUME)
    assert c["ops_cost_per_fail_inr"] == 180            # ₹180/h x 40 min + ₹60
    assert c["revenue_lost_per_fail_inr"] == 300        # 30% x ₹1,000
    assert c["cost_per_100_slots_inr"] == 4800          # 10 x (180 + 300)
    assert c["fails_saved_per_100"] == 2.0              # 10 x 0.4 x 0.5
    assert c["revenue_protected_per_100_inr"] == 600


def test_model_beats_heatmap_baseline_and_random():
    _, _, test_df = _model()
    assert capture(test_df, "risk") > capture(test_df, "baseline") > 0.2
