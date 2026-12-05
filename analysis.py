"""Slot-risk analysis: runs the SQL on Neon, trains the miss-risk tree, sizes the cost, and writes
model/metrics.json, report charts, Tableau extracts and app/data.js. Synthetic data."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.tree import DecisionTreeClassifier, export_text  # noqa: E402

import helpers  # noqa: E402

ROOT = Path(__file__).parent
BANDS = ["06-08", "08-10", "10-12", "12-14", "14-16", "16-18"]
FEATURES = ["band_idx", "stops_in_band", "distance_km", "tenure_months", "lead_time_hours", "is_sunday", "fasting_test"]
TEST_FROM = "2026-10-19"  # weeks 1-6 train, weeks 7-8 test
TOP = 0.2  # top-risk quintile

# Cost assumptions (illustrative, not company figures). Shown in README and report.
ASSUME = {
    "phleb_cost_per_hour_inr": 180,      # loaded cost of a phlebotomist hour
    "minutes_lost_per_fail": 40,         # wasted trip, re-route, revisit
    "rebooking_contact_inr": 60,         # support contact + rescheduling
    "share_not_rebooking": 0.3,          # failed patients who drop the test
    "share_fixed_when_flagged": 0.5,     # flagged slots saved by a call-back or buffer phlebotomist
}


def prepare(b: pd.DataFrame, phlebs: pd.DataFrame) -> pd.DataFrame:
    df = b.merge(phlebs[["phlebotomist_id", "tenure_months"]], on="phlebotomist_id")
    df["band_idx"] = df["slot_band"].map(BANDS.index)
    df["is_sunday"] = (df["weekday"] == "Sun").astype(int)
    df["fail"] = (df["status"] != "on_time").astype(int)
    return df


def capture(df: pd.DataFrame, score: str, frac: float = TOP) -> float:
    """Share of failed slots that land in the top `frac` of slots by `score`. 0 when there are no failures."""
    fails = df["fail"].sum()
    if fails == 0:
        return 0.0
    k = max(1, round(len(df) * frac))
    return float(df.nlargest(k, score)["fail"].sum() / fails)


def cost(fail_rate: float, caught: float, avg_value: float, a: dict = ASSUME) -> dict:
    """Per 100 slots: what failures cost, and what flagging the top quintile protects."""
    fails = 100 * fail_rate
    per_fail_ops = a["phleb_cost_per_hour_inr"] * a["minutes_lost_per_fail"] / 60 + a["rebooking_contact_inr"]
    per_fail_rev = a["share_not_rebooking"] * avg_value
    saved = fails * caught * a["share_fixed_when_flagged"]
    return {
        "fails_per_100": round(fails, 1),
        "ops_cost_per_fail_inr": round(per_fail_ops),
        "revenue_lost_per_fail_inr": round(per_fail_rev),
        "cost_per_100_slots_inr": round(fails * (per_fail_ops + per_fail_rev)),
        "fails_saved_per_100": round(saved, 1),
        "revenue_protected_per_100_inr": round(saved * per_fail_rev),
        "ops_cost_saved_per_100_inr": round(saved * per_fail_ops),
    }


def train(df: pd.DataFrame):
    train_df, test_df = df[df["slot_date"] < TEST_FROM].copy(), df[df["slot_date"] >= TEST_FROM].copy()
    tree = DecisionTreeClassifier(max_depth=4, min_samples_leaf=80, random_state=0)
    tree.fit(train_df[FEATURES], train_df["fail"])
    test_df["risk"] = tree.predict_proba(test_df[FEATURES])[:, 1]
    # Baseline: the plain heatmap, i.e. historical city x band fail rate from the training weeks.
    hist = train_df.groupby(["city", "slot_band"])["fail"].mean().rename("baseline")
    test_df = test_df.join(hist, on=["city", "slot_band"])
    return tree, train_df, test_df


def reasons(r) -> str:
    out = []
    if r.stops_in_band >= 3: out.append(f"{r.stops_in_band} stops in band")
    if r.tenure_months <= 2: out.append("new phlebotomist")
    if r.distance_km >= 12: out.append(f"{r.distance_km:.0f} km away")
    if r.lead_time_hours < 12: out.append("booked late")
    if r.band_idx == 0: out.append("06-08 rush")
    return ", ".join(out) or "mixed factors"


def charts(heat: pd.DataFrame, test_df: pd.DataFrame) -> None:
    plt.rcParams.update({"font.family": "Helvetica", "font.size": 9, "axes.edgecolor": "#666666",
                         "axes.labelcolor": "#191919", "xtick.color": "#666666", "ytick.color": "#666666"})
    pivot = heat.pivot(index="city", columns="slot_band", values="fail_pct")
    pivot = pivot.loc[pivot.mean(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.imshow(pivot.values, aspect="auto", cmap=matplotlib.colors.LinearSegmentedColormap.from_list("b", ["#cce3fd", "#0e3d7e"]))
    lo, hi = pivot.values.min(), pivot.values.max()
    ax.set_xticks(range(len(pivot.columns)), pivot.columns)
    ax.set_yticks(range(len(pivot.index)), pivot.index)
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            v = pivot.values[i, j]
            ax.text(j, i, f"{v:.0f}%", ha="center", va="center", color="#ffffff" if (v - lo) / (hi - lo) > 0.5 else "#191919")
    ax.set_title("Failed slots (missed or >30 min late), % by city and slot band", loc="left", fontsize=10)
    for s in ax.spines.values(): s.set_visible(False)
    fig.tight_layout(); fig.savefig(ROOT / "report" / "heatmap.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    xs = np.linspace(0, 1, 51)
    for col, label, color in [("risk", "Decision tree", "#257de0"), ("baseline", "Heatmap baseline", "#f47230")]:
        ys = [capture(test_df, col, x) if x > 0 else 0 for x in xs]
        ax.plot(xs * 100, np.array(ys) * 100, color=color, lw=2, label=label)
    ax.plot([0, 100], [0, 100], color="#999999", lw=1, ls="--", label="Random")
    ax.axvline(TOP * 100, color="#cccccc", lw=1)
    ax.set_xlabel("Share of slots flagged, riskiest first (%)"); ax.set_ylabel("Share of failures caught (%)")
    ax.set_title("Failures caught vs slots flagged (test weeks)", loc="left", fontsize=10)
    ax.legend(frameon=False, loc="lower right"); ax.grid(color="#eeeeee", lw=0.5)
    for s in ["top", "right"]: ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(ROOT / "report" / "capture.png", dpi=200); plt.close(fig)


def main() -> dict:
    eng = helpers.engine()
    helpers.load(eng)
    sql = {name: helpers.run(name, eng) for name in helpers.queries()}
    df = prepare(pd.read_csv(ROOT / "data" / "bookings.csv"), pd.read_csv(ROOT / "data" / "phlebotomists.csv"))

    tree, train_df, test_df = train(df)
    test_rate = test_df["fail"].mean()
    m = {
        "slots": len(df), "fail_rate": round(df["fail"].mean(), 4),
        "missed_rate": round((df["status"] == "missed").mean(), 4),
        "late_rate": round((df["status"] == "late").mean(), 4),
        "train_slots": len(train_df), "test_slots": len(test_df), "test_fail_rate": round(test_rate, 4),
        "capture_top20_tree": round(capture(test_df, "risk"), 4),
        "capture_top20_baseline": round(capture(test_df, "baseline"), 4),
        "precision_top20_tree": round(test_df.nlargest(round(len(test_df) * TOP), "risk")["fail"].mean(), 4),
        "auc_tree": round(roc_auc_score(test_df["fail"], test_df["risk"]), 3),
        "auc_baseline": round(roc_auc_score(test_df["fail"], test_df["baseline"]), 3),
        "feature_importance": {f: round(v, 3) for f, v in sorted(zip(FEATURES, tree.feature_importances_), key=lambda t: -t[1])},
        "avg_test_value_inr": round(df["test_value_inr"].mean()),
        "pending_sync_share_prepaid": round((df.loc[df.payment_mode == "prepaid", "payment_status"] == "pending_sync").mean(), 4),
        "assumptions": ASSUME,
    }
    m["cost"] = cost(m["test_fail_rate"], m["capture_top20_tree"], m["avg_test_value_inr"])
    m["sql"] = {k: v.to_dict(orient="records") for k, v in sql.items()}
    m["sql_rows"] = {k: len(v) for k, v in sql.items()}

    (ROOT / "model").mkdir(exist_ok=True)
    (ROOT / "model" / "tree.txt").write_text(export_text(tree, feature_names=FEATURES))
    (ROOT / "model" / "metrics.json").write_text(json.dumps(m, indent=2, default=str))

    charts(sql["slot_heatmap"], test_df)
    (ROOT / "tableau").mkdir(exist_ok=True)
    test_df.assign(reason=test_df.apply(reasons, axis=1))[
        ["booking_id", "slot_date", "city", "zone", "slot_band", "phlebotomist_id", "stops_in_band", "distance_km",
         "tenure_months", "lead_time_hours", "risk", "baseline", "status", "fail", "test_value_inr", "reason"]
    ].round(3).to_csv(ROOT / "tableau" / "scored_slots.csv", index=False)
    sql["slot_heatmap"].to_csv(ROOT / "tableau" / "slot_heatmap.csv", index=False)

    rows = [[int(r.booking_id), r.slot_date, r.city, r.zone, r.band_idx, r.phlebotomist_id, int(r.stops_in_band),
             float(r.distance_km), int(r.tenure_months), round(float(r.risk), 3), int(r.fail), reasons(r)]
            for r in test_df.itertuples()]
    (ROOT / "app" / "data.js").write_text(
        "// Generated by analysis.py from synthetic data: test-week bookings with tree risk scores.\n"
        f"const BANDS = {json.dumps(BANDS)};\nconst ROWS = {json.dumps(rows, separators=(',', ':'))};\n")
    return m


if __name__ == "__main__":
    m = main()
    print(json.dumps({k: v for k, v in m.items() if k not in ("sql",)}, indent=2, default=str))
