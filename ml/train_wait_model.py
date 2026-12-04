"""
Wait-time prediction model: training, comparison aur save.

Kya karta hai:
  1. dataset load karta hai (generate_dataset.py ka banaya hua CSV)
  2. din ke hisab se split: pehle ke din = train, phir validation, aakhri 20% din = test
     (random split nahi, kyunke ek hi din ke rows aapas me milte julte hote hain, wo leak karta hai)
  3. Baseline (hamara purana formula) aur 3 ML models compare karta hai
  4. Validation par sab se behtar model chunta hai, usay train+validation par dobara train karta hai
  5. Do chhote model aur banata hai jo wait ki RANGE batate hain (10% aur 90% quantile):
     "80% imkaan hai ke wait X se Y minute ke beech ho". Ye zaroori hai, kyunke har consultation ka
     waqt random hota hai aur koi bhi model ek hadd se zyada exact nahi ho sakta
  6. Test par final result, graphs aur model save karta hai

Chalane ka tareeqa:   python train_wait_model.py
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
DATA_PATH = HERE / "data" / "queue_snapshots.csv"
MODEL_PATH = HERE / "trained_models" / "wait_time_model.joblib"
REPORT_DIR = HERE / "reports"

# Ye features backend me bhi bilkul isi naam aur order me banenge (backend/app/services/wait_model.py)
NUMERIC = ["patients_ahead", "serving", "serving_elapsed", "elderly_ahead",
           "doctor_avg_consult", "recent_pace", "completed_today", "hour_of_day", "day_of_week"]
CATEGORICAL = ["department"]
FEATURES = NUMERIC + CATEGORICAL
TARGET = "wait_minutes"
SEED = 42
GB_PARAMS = dict(max_iter=400, learning_rate=0.06, max_leaf_nodes=24, min_samples_leaf=40,
                 l2_regularization=1.0, early_stopping=True, validation_fraction=0.15, random_state=SEED)
LOW_Q, HIGH_Q = 0.10, 0.90   # range: 10% se 90% (yaani 80% imkaan)


def make_pipeline(model):
    pre = ColumnTransformer(
        [("dept", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL)],
        remainder="passthrough",
        sparse_threshold=0,
    )
    return Pipeline([("prep", pre), ("model", model)])


def baseline_formula(df):
    """Hamara abhi ka system: (jo andar hai + jo pehle waiting hain) x doctor ka configured average."""
    return (df["serving"] + df["patients_ahead"]) * df["doctor_avg_consult"]


def metrics(y_true, y_pred):
    err = np.abs(y_true - y_pred)
    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "RMSE": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "R2": float(r2_score(y_true, y_pred)),
        "within_5_min_%": float(100 * (err <= 5).mean()),
        "within_10_min_%": float(100 * (err <= 10).mean()),
    }


def main():
    if not DATA_PATH.exists():
        sys.exit("Dataset nahi mila. Pehle chalayein:  python generate_dataset.py")

    df = pd.read_csv(DATA_PATH)
    print(f"Dataset: {len(df):,} rows, {df['date'].nunique()} din, {df['doctor_id'].nunique()} doctors")

    # ---- din ke hisab se split ----
    days = sorted(df["date"].unique())
    train_end = int(len(days) * 0.64)
    val_end = int(len(days) * 0.80)
    train = df[df["date"].isin(days[:train_end])]
    val = df[df["date"].isin(days[train_end:val_end])]
    test = df[df["date"].isin(days[val_end:])]
    print(f"Train: {len(train):,} rows ({train_end} din) | Validation: {len(val):,} ({val_end - train_end} din) "
          f"| Test: {len(test):,} ({len(days) - val_end} din)\n")

    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(n_estimators=120, min_samples_leaf=8, max_features=0.7,
                                               n_jobs=-1, random_state=SEED),
        # loss="absolute_error": average ki jagah median predict karta hai, jo MAE ke liye behtar hai
        "Gradient Boosting": HistGradientBoostingRegressor(loss="absolute_error", **GB_PARAMS),
    }

    # ---- validation par muqabla ----
    rows = [{"model": "Baseline (formula)", **{f"val_{k}": v for k, v in
                                                metrics(val[TARGET], baseline_formula(val)).items()}}]
    fitted = {}
    for name, model in candidates.items():
        pipe = make_pipeline(model).fit(train[FEATURES], train[TARGET])
        fitted[name] = pipe
        rows.append({"model": name, **{f"val_{k}": v for k, v in
                                       metrics(val[TARGET], pipe.predict(val[FEATURES])).items()}})
    comparison = pd.DataFrame(rows)
    print("=== Validation par muqabla (kam MAE behtar hai) ===")
    print(comparison[["model", "val_MAE", "val_RMSE", "val_R2", "val_within_5_min_%"]].round(2).to_string(index=False))

    best_name = comparison[comparison["model"] != "Baseline (formula)"].sort_values("val_MAE").iloc[0]["model"]
    print(f"\nValidation par sab se behtar: {best_name}")

    # ---- best model ko train+validation par dobara train karein ----
    trainval = pd.concat([train, val])
    final = make_pipeline(candidates[best_name].__class__(**candidates[best_name].get_params()))
    final.fit(trainval[FEATURES], trainval[TARGET])

    # ---- range ke do model ----
    # Sirf un rows par jahan queue me koi ho. (Khali queue me wait 0 hai, aur 0 wale bohat zyada rows
    # hone se quantile model ke shuru me sab gradient ek jaise ban jate hain aur wo kuch seekh nahi pata.)
    busy = trainval[(trainval["patients_ahead"] + trainval["serving"]) > 0]
    range_params = {**GB_PARAMS, "early_stopping": False, "max_iter": 250, "learning_rate": 0.1}
    low_model = make_pipeline(HistGradientBoostingRegressor(loss="quantile", quantile=LOW_Q, **range_params))
    high_model = make_pipeline(HistGradientBoostingRegressor(loss="quantile", quantile=HIGH_Q, **range_params))
    low_model.fit(busy[FEATURES], busy[TARGET])
    high_model.fit(busy[FEATURES], busy[TARGET])

    # ---- test par final result (ye data model ne kabhi nahi dekha) ----
    test = test.copy()
    test["pred_model"] = np.clip(final.predict(test[FEATURES]), 0, None)
    test["pred_baseline"] = baseline_formula(test)
    empty = (test["patients_ahead"] + test["serving"]) == 0
    test["pred_low"] = np.clip(low_model.predict(test[FEATURES]), 0, None).clip(max=test["pred_model"])
    test["pred_high"] = np.clip(high_model.predict(test[FEATURES]), 0, None).clip(min=test["pred_model"])
    test.loc[empty, "pred_low"] = 0.0      # khali queue: koi intezar nahi
    test.loc[empty, "pred_high"] = test.loc[empty, "pred_model"]
    results = {
        "Baseline (formula)": metrics(test[TARGET], test["pred_baseline"]),
        best_name: metrics(test[TARGET], test["pred_model"]),
    }
    # baqi models bhi test par (sirf report ke liye, chunav validation se hua)
    for name, pipe in fitted.items():
        if name != best_name:
            results[name] = metrics(test[TARGET], np.clip(pipe.predict(test[FEATURES]), 0, None))

    print("\n=== TEST result (final) ===")
    table = pd.DataFrame(results).T.round(2)
    print(table.to_string())
    gain = 100 * (1 - results[best_name]["MAE"] / results["Baseline (formula)"]["MAE"])
    print(f"\nMAE me kami (baseline ke muqable): {gain:.1f}%")

    inside = ((test[TARGET] >= test["pred_low"]) & (test[TARGET] <= test["pred_high"]))
    coverage = float(100 * inside.mean())
    width = float((test["pred_high"] - test["pred_low"]).mean())
    print(f"\nRange (10%-90%): asal wait {coverage:.1f}% dafa range ke andar aaya (ideal 80%), "
          f"range ki average chorai {width:.1f} minute")

    # ---- kahan behtar, kahan nahi ----
    test["total_ahead"] = test["patients_ahead"] + test["serving"]
    test["bucket"] = pd.cut(test["total_ahead"], [-1, 0, 2, 5, 10, 1000], labels=["0", "1-2", "3-5", "6-10", "11+"])
    test["abs_model"] = (test[TARGET] - test["pred_model"]).abs()
    test["abs_base"] = (test[TARGET] - test["pred_baseline"]).abs()
    by_bucket = test.groupby("bucket", observed=True)[["abs_base", "abs_model"]].mean().round(2)
    by_bucket["rows"] = test.groupby("bucket", observed=True).size()
    print("\n=== MAE queue ki length ke hisab se (aap se pehle kitne) ===")
    print(by_bucket.rename(columns={"abs_base": "Baseline MAE", "abs_model": "Model MAE"}).to_string())

    # ---- feature importance ----
    sample = test.sample(min(15000, len(test)), random_state=SEED)
    imp = permutation_importance(final, sample[FEATURES], sample[TARGET], n_repeats=3, random_state=SEED,
                                 scoring="neg_mean_absolute_error", n_jobs=1)
    importance = pd.Series(imp.importances_mean, index=FEATURES).sort_values(ascending=False)
    print("\n=== Feature importance (shuffle karne par MAE kitna barhta hai) ===")
    print(importance.round(2).to_string())

    # ---- graphs ----
    REPORT_DIR.mkdir(exist_ok=True)
    plot_sample = test.sample(min(3000, len(test)), random_state=SEED)
    lim = float(np.percentile(test[TARGET], 99))

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharex=True, sharey=True)
    for ax, col, title in ((axes[0], "pred_baseline", "Purana formula"), (axes[1], "pred_model", f"AI model ({best_name})")):
        ax.scatter(plot_sample[TARGET], plot_sample[col], s=6, alpha=0.35, color="#0d9488")
        ax.plot([0, lim], [0, lim], "r--", linewidth=1)
        ax.set_xlim(0, lim); ax.set_ylim(0, lim)
        ax.set_title(title); ax.set_xlabel("Asal wait (minute)")
    axes[0].set_ylabel("Predicted wait (minute)")
    fig.suptitle("Predicted vs Actual (laal line = perfect prediction)")
    fig.tight_layout(); fig.savefig(REPORT_DIR / "predicted_vs_actual.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    x = np.arange(len(by_bucket)); w = 0.38
    ax.bar(x - w / 2, by_bucket["abs_base"], w, label="Purana formula", color="#94a3b8")
    ax.bar(x + w / 2, by_bucket["abs_model"], w, label="AI model", color="#0d9488")
    ax.set_xticks(x); ax.set_xticklabels(by_bucket.index)
    ax.set_xlabel("Aap se pehle kitne patients"); ax.set_ylabel("MAE (minute)")
    ax.set_title("Error queue ki length ke hisab se (kam behtar hai)"); ax.legend()
    fig.tight_layout(); fig.savefig(REPORT_DIR / "mae_by_queue_length.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    importance.sort_values().plot.barh(ax=ax, color="#0d9488")
    ax.set_xlabel("MAE me izafa jab ye feature shuffle kiya (zyada = zyada ahem)")
    ax.set_title("Feature importance")
    fig.tight_layout(); fig.savefig(REPORT_DIR / "feature_importance.png", dpi=130); plt.close(fig)

    # ---- save ----
    MODEL_PATH.parent.mkdir(exist_ok=True)
    bundle = {
        "pipeline": final,
        "pipeline_low": low_model,
        "pipeline_high": high_model,
        "range_quantiles": [LOW_Q, HIGH_Q],
        "range_notes": "khali queue (patients_ahead + serving == 0) par range [0, point] rakhein",
        "features": FEATURES,
        "model_name": best_name,
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "test_metrics": results[best_name],
        "baseline_test_metrics": results["Baseline (formula)"],
    }
    joblib.dump(bundle, MODEL_PATH, compress=3)

    report = {
        "dataset_rows": int(len(df)), "test_rows": int(len(test)), "best_model": best_name,
        "test": results, "mae_improvement_%": round(gain, 1),
        "range_80pct": {"coverage_%": round(coverage, 1), "avg_width_min": round(width, 1)},
        "mae_by_queue_length": by_bucket.reset_index().astype({"bucket": str}).to_dict("records"),
        "feature_importance": importance.round(3).to_dict(),
        "sklearn_version": sklearn.__version__,
    }
    (REPORT_DIR / "wait_time_metrics.json").write_text(json.dumps(report, indent=2))
    table.to_csv(REPORT_DIR / "model_comparison_test.csv")
    print(f"\nModel save ho gaya: {MODEL_PATH}")
    print(f"Reports: {REPORT_DIR}")


if __name__ == "__main__":
    main()
