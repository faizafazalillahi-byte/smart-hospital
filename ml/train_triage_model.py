"""
Triage (urgency) model: training, muqabla aur save.

The model gives the priority from the patient's age, vitals and symptoms:
  1 = Critical, 2 = High, 3 = Medium, 4 = Low.

There are 3 special features:
  1. Mistakes do not cost the same: calling a Critical patient Low is much worse than calling a Low patient Medium.
     So the decision uses the model's probabilities to choose the "lowest loss" priority (cost matrix).
  2. There are SAFETY RULES on top of the model (backend/app/services/triage_rules.py). Final = the more urgent of (model, rules).
  3. We look at the RECALL of Critical patients and at UNDER-TRIAGE (calling a patient less urgent than they are), more than at "accuracy".

How to run:   python train_triage_model.py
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
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "backend"))
from app.services.triage_rules import PRIORITY_LABELS, SYMPTOMS, VITAL_KEYS, rule_floor  # noqa: E402

DATA_PATH = HERE / "data" / "triage_patients.csv"
MODEL_PATH = HERE / "trained_models" / "triage_model.joblib"
REPORT_DIR = HERE / "reports"

SYMPTOM_KEYS = list(SYMPTOMS)   # from the backend rules file, so training and the backend always use the same list
FEATURES = ["age", "heart_rate", "bp_systolic", "bp_diastolic", "temperature", "spo2", "pain_level"] + SYMPTOM_KEYS
TARGET = "priority"
CLASSES = [1, 2, 3, 4]
SEED = 42


def make_cost_matrix():
    """cost[actual][predicted]. A correct prediction = 0.
    Under-triage (calling a patient less urgent) is expensive; the more urgent the real case, the more expensive.
    Over-triage (calling a patient more urgent) is cheap: only a little time is wasted."""
    under_weight = {1: 10, 2: 5, 3: 2}
    cost = np.zeros((4, 4))
    for t in CLASSES:
        for p in CLASSES:
            if p > t:
                cost[t - 1, p - 1] = under_weight[t] * (p - t)
            elif p < t:
                cost[t - 1, p - 1] = 1.0 * (t - p)
    return cost


COST = make_cost_matrix()


def decide(proba, cost=COST):
    """The priority with the lowest expected loss, from the probabilities."""
    expected = proba @ cost            # (n, 4): expected cost for each estimate
    return np.array(CLASSES)[expected.argmin(axis=1)]


def apply_rules(df, preds):
    """Final = zyada urgent (model, rules). Zyada urgent = chhota number."""
    floors = np.array([
        rule_floor(int(r.age), {k: getattr(r, k) for k in VITAL_KEYS},
                   [s for s in SYMPTOM_KEYS if getattr(r, s)])[0]
        for r in df.itertuples()
    ])
    return np.minimum(preds, floors), floors


def evaluate(y_true, y_pred):
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    cm = confusion_matrix(y_true, y_pred, labels=CLASSES)
    prec, rec, f1, _ = precision_recall_fscore_support(y_true, y_pred, labels=CLASSES, zero_division=0)
    cost = float(np.mean(COST[y_true - 1, y_pred - 1]))
    severe = y_true <= 2
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro")),
        "critical_recall": float(rec[0]),
        "critical_precision": float(prec[0]),
        "high_recall": float(rec[1]),
        "under_triage_%": float(100 * (y_pred > y_true).mean()),
        "over_triage_%": float(100 * (y_pred < y_true).mean()),
        "severe_missed_%": float(100 * (y_pred[severe] >= 3).mean()),   # Critical/High patients who were called Medium or Low
        "mean_cost": cost,
        "confusion": cm.tolist(),
        "per_class_recall": {PRIORITY_LABELS[c]: float(r) for c, r in zip(CLASSES, rec)},
        "per_class_precision": {PRIORITY_LABELS[c]: float(p) for c, p in zip(CLASSES, prec)},
    }


def candidates():
    return {
        "Logistic Regression": Pipeline([("scale", StandardScaler()),
                                         ("model", LogisticRegression(max_iter=3000))]),
        "Random Forest": Pipeline([("model", RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, n_jobs=-1, random_state=SEED))]),
        "Gradient Boosting": Pipeline([("model", HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.06, max_leaf_nodes=20, min_samples_leaf=30,
            l2_regularization=1.0, early_stopping=True, random_state=SEED))]),
    }


def main():
    if not DATA_PATH.exists():
        sys.exit("Dataset not found. Run first:  python generate_triage_dataset.py")
    df = pd.read_csv(DATA_PATH)
    print(f"Dataset: {len(df):,} patients")

    # Stratified split (equal share of each class): train 60%, validation 20%, test 20%
    trainval, test = train_test_split(df, test_size=0.20, stratify=df[TARGET], random_state=SEED)
    train, val = train_test_split(trainval, test_size=0.25, stratify=trainval[TARGET], random_state=SEED)
    print(f"Train: {len(train):,} | Validation: {len(val):,} | Test: {len(test):,}\n")

    # ---- comparison on validation (with the cost-sensitive decision) ----
    rows, fitted = [], {}
    for name, pipe in candidates().items():
        pipe.fit(train[FEATURES], train[TARGET])
        fitted[name] = pipe
        proba = pipe.predict_proba(val[FEATURES])
        m_arg = evaluate(val[TARGET], np.array(CLASSES)[proba.argmax(axis=1)])
        m_cost = evaluate(val[TARGET], decide(proba))
        rows.append({"model": name, "argmax_accuracy": m_arg["accuracy"], "argmax_critical_recall": m_arg["critical_recall"],
                     "cost_accuracy": m_cost["accuracy"], "cost_critical_recall": m_cost["critical_recall"],
                     "cost_mean_cost": m_cost["mean_cost"]})
    comparison = pd.DataFrame(rows)
    print("=== Comparison on validation (lower mean_cost = better) ===")
    print(comparison.round(3).to_string(index=False))
    best_name = comparison.sort_values("cost_mean_cost").iloc[0]["model"]
    print(f"\nBest on validation: {best_name}")

    # ---- retrain the best on train+validation ----
    final = candidates()[best_name].fit(trainval[FEATURES], trainval[TARGET])

    # ---- test: all variants ----
    proba = final.predict_proba(test[FEATURES])
    y = test[TARGET].to_numpy()
    p_argmax = np.array(CLASSES)[proba.argmax(axis=1)]
    p_cost = decide(proba)
    p_final, floors = apply_rules(test, p_cost)
    p_rules_only = np.where(floors < 4, floors, 3)      # rule lage to wo, warna Medium (untriaged jaisa)
    variants = {
        "All Medium (current system)": np.full(len(y), 3),
        "Safety rules only": p_rules_only,
        "Model (argmax)": p_argmax,
        "Model (cost-sensitive)": p_cost,
        "Model + safety rules (FINAL)": p_final,
    }
    results = {name: evaluate(y, pred) for name, pred in variants.items()}

    table = pd.DataFrame({n: {k: v for k, v in m.items() if not isinstance(v, (list, dict))}
                          for n, m in results.items()}).T
    show = table[["accuracy", "macro_f1", "critical_recall", "high_recall", "under_triage_%", "over_triage_%",
                  "severe_missed_%", "mean_cost"]]
    print("\n=== TEST result (the model never saw this data) ===")
    print(show.round(3).to_string())

    fin = results["Model + safety rules (FINAL)"]
    print("\n=== Confusion matrix of the final system (row = actual, column = predicted) ===")
    print(pd.DataFrame(fin["confusion"], index=[f"asal {PRIORITY_LABELS[c]}" for c in CLASSES],
                       columns=[PRIORITY_LABELS[c] for c in CLASSES]).to_string())
    print("\nPer-class recall (final):", {k: round(v, 3) for k, v in fin["per_class_recall"].items()})
    print("Per-class precision (final):", {k: round(v, 3) for k, v in fin["per_class_precision"].items()})

    # Critical jo chhoot gaye: kyun?
    missed = test[(y == 1) & (p_final >= 2)]
    print(f"\nCritical patients jo chhoot gaye (High/Medium/Low kaha gaya): {len(missed)} / {int((y == 1).sum())} "
          f"(of these, {int((missed[SYMPTOM_KEYS].sum(axis=1) == 0).sum())} had no symptom ticked)")

    # ---- real benefit of the safety rules ----
    # (1) the most dangerous mistake: calling an actual Critical patient Medium or Low
    # (2) if the model is broken (for example a bug makes it say "Low" for half the cases), how much the rules save
    crit = y == 1
    worst_model = float(100 * (p_cost[crit] >= 3).mean())
    worst_final = float(100 * (p_final[crit] >= 3).mean())
    broken = np.where(np.random.default_rng(0).random(len(y)) < 0.5, 4, p_cost)
    broken_rules, _ = apply_rules(test, broken)
    worst_broken = float(100 * (broken[crit] >= 3).mean())
    worst_broken_rules = float(100 * (broken_rules[crit] >= 3).mean())
    print("\n=== Real benefit of the safety rules (real Critical patients called Medium/Low) ===")
    print(f"  Model akela:                      {worst_model:.2f}%")
    print(f"  Model + safety rules (FINAL):     {worst_final:.2f}%")
    print(f"  Kharab model (50% cases me Low):  {worst_broken:.1f}%")
    print(f"  Kharab model + safety rules:      {worst_broken_rules:.1f}%")

    # ---- feature importance ----
    sample = test.sample(min(4000, len(test)), random_state=SEED)
    imp = permutation_importance(final, sample[FEATURES], sample[TARGET], n_repeats=3, random_state=SEED,
                                 scoring="f1_macro", n_jobs=1)
    importance = pd.Series(imp.importances_mean, index=FEATURES).sort_values(ascending=False)
    print("\n=== Feature importance (how much macro-F1 drops when shuffled) ===")
    print(importance.round(3).head(8).to_string())

    # ---- graphs ----
    REPORT_DIR.mkdir(exist_ok=True)
    labels = [PRIORITY_LABELS[c] for c in CLASSES]
    cm = np.array(fin["confusion"], dtype=float)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(4)); ax.set_xticklabels(labels); ax.set_yticks(range(4)); ax.set_yticklabels(labels)
    ax.set_xlabel("Predicted (AI + rules)"); ax.set_ylabel("Actual priority")
    for i in range(4):
        for j in range(4):
            ax.text(j, i, f"{100 * cmn[i, j]:.0f}%\n({int(cm[i, j])})", ha="center", va="center",
                    color="white" if cmn[i, j] > 0.5 else "black", fontsize=9)
    ax.set_title("Confusion matrix (% of each row)")
    fig.tight_layout(); fig.savefig(REPORT_DIR / "triage_confusion_matrix.png", dpi=130); plt.close(fig)

    names = ["Model (argmax)", "Model (cost-sensitive)", "Model + safety rules (FINAL)"]
    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    x = np.arange(4); w = 0.26
    for k, n in enumerate(names):
        vals = [100 * results[n]["per_class_recall"][l] for l in labels]
        ax.bar(x + (k - 1) * w, vals, w, label=n, color=["#94a3b8", "#0d9488", "#7c3aed"][k])
    ax.set_xticks(x); ax.set_xticklabels(labels); ax.set_ylabel("Recall %"); ax.set_ylim(0, 105)
    ax.set_title("Recall per priority (how many real patients were caught)"); ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout(); fig.savefig(REPORT_DIR / "triage_recall_by_class.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    importance.sort_values().tail(12).plot.barh(ax=ax, color="#0d9488")
    ax.set_xlabel("Drop in macro-F1 when this feature is shuffled"); ax.set_title("Triage: feature importance")
    fig.tight_layout(); fig.savefig(REPORT_DIR / "triage_feature_importance.png", dpi=130); plt.close(fig)

    # ---- save ----
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({
        "pipeline": final, "features": FEATURES, "classes": CLASSES, "cost_matrix": COST.tolist(),
        "model_name": best_name, "trained_at": datetime.now().isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "test_metrics_model_only": {k: v for k, v in results["Model (cost-sensitive)"].items() if not isinstance(v, (list, dict))},
        "test_metrics_final": {k: v for k, v in fin.items() if not isinstance(v, (list, dict))},
        "disclaimer": "Trained on synthetic data. Not clinically validated. Decision support only.",
    }, MODEL_PATH, compress=3)
    (REPORT_DIR / "triage_metrics.json").write_text(json.dumps({
        "best_model": best_name, "cost_matrix": COST.tolist(), "test": results,
        "critical_to_medium_or_low_%": {"model_only": worst_model, "final": worst_final,
                                        "broken_model": worst_broken, "broken_model_plus_rules": worst_broken_rules},
        "feature_importance": importance.round(4).to_dict(), "sklearn_version": sklearn.__version__,
    }, indent=2))
    show.to_csv(REPORT_DIR / "triage_comparison_test.csv")
    print(f"\nModel save ho gaya: {MODEL_PATH}")


if __name__ == "__main__":
    main()
