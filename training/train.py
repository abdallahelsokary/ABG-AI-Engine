"""Train the Random Forest ABG classifier from a real, clinician-adjudicated CSV.

Usage:
    python -m training.train --data path/to/adjudicated.csv --out artifacts

Nothing is trained if no valid dataset is supplied.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

from abg_ai import __version__
from abg_ai.validation import FEATURE_COLUMNS

from .dataset import MIN_PATIENTS, MIN_ROWS, NO_DATASET_MESSAGE, load_csv, validate_dataset
from .evaluate import evaluate_model

MODEL_FILE = "abg_rf_model.joblib"
META_FILE = "abg_model_metadata.json"
REPORT_FILE = "abg_evaluation_report.txt"


class TrainingError(RuntimeError):
    pass


def build_pipeline(n_estimators: int = 300, seed: int = 42) -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("rf", RandomForestClassifier(n_estimators=n_estimators, class_weight="balanced_subsample",
                                      random_state=seed, n_jobs=1)),
    ])


def grouped_split(df, test_size: float = 0.25, seed: int = 42):
    """Patient-grouped, class-stratified split. Guarantees no patient appears in both sets."""
    n_splits = max(2, round(1.0 / test_size))
    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    train_idx, test_idx = next(sgkf.split(df[list(FEATURE_COLUMNS)], df["label"], groups=df["patient_id"]))
    tr, te = df.iloc[train_idx], df.iloc[test_idx]
    overlap = set(tr["patient_id"]) & set(te["patient_id"])
    if overlap:  # defensive; should be impossible
        raise TrainingError(f"Patient leakage detected between train and test ({len(overlap)} patients).")
    return tr, te


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def train(data_path, out_dir="artifacts", test_size: float = 0.25, seed: int = 42, n_estimators: int = 300,
          min_rows: int = MIN_ROWS, min_patients: int = MIN_PATIENTS) -> dict[str, Any]:
    data_path = Path(data_path)
    if not data_path.exists():
        raise TrainingError(f"Dataset not found: {data_path}. " + NO_DATASET_MESSAGE)
    df = load_csv(data_path)
    report, clean = validate_dataset(df, min_rows=min_rows, min_patients=min_patients)
    if not report.ok:
        if len(df) == 0:
            raise TrainingError(NO_DATASET_MESSAGE)
        raise TrainingError("Dataset validation failed:\n- " + "\n- ".join(report.errors))

    tr, te = grouped_split(clean, test_size=test_size, seed=seed)
    pipe = build_pipeline(n_estimators, seed)
    pipe.fit(tr[list(FEATURE_COLUMNS)], tr["label"])
    metrics = evaluate_model(pipe, te[list(FEATURE_COLUMNS)], te["label"])

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    model_path = out / MODEL_FILE
    joblib.dump(pipe, model_path)
    meta = {
        "project_version": __version__,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "model_type": "RandomForestClassifier (median imputation + missing indicators)",
        "feature_columns": list(FEATURE_COLUMNS),
        "classes_in_training": [str(c) for c in pipe.classes_],
        "random_seed": seed,
        "n_estimators": n_estimators,
        "split": {"method": "StratifiedGroupKFold by patient_id", "test_size_target": test_size,
                  "n_train_rows": int(len(tr)), "n_test_rows": int(len(te)),
                  "n_train_patients": int(tr["patient_id"].nunique()), "n_test_patients": int(te["patient_id"].nunique()),
                  "patient_overlap": 0},
        "dataset": {"sha256": _sha256(data_path), "class_counts": report.class_counts,
                    "class_patient_counts": report.class_patient_counts, "warnings": report.warnings},
        "metrics": {k: v for k, v in metrics.items() if k != "classification_report_text"},
        "model_sha256": _sha256(model_path),
        "calibrated": False,
        "clinically_validated": False,
        "notice": ("Research prototype. Internal test metrics do not establish clinical validity. Model scores are "
                   "uncalibrated random-forest vote fractions."),
    }
    (out / META_FILE).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (out / REPORT_FILE).write_text(
        f"Accuracy: {metrics['accuracy']:.4f}\nBalanced accuracy: {metrics['balanced_accuracy']:.4f}\n\n"
        f"{metrics['classification_report_text']}\nLabels: {metrics['confusion_matrix_labels']}\n"
        f"Confusion matrix (rows=true, cols=predicted):\n{np.array(metrics['confusion_matrix'])}\n\n{metrics['note']}\n",
        encoding="utf-8")
    return meta


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Train the ABG Random Forest on a clinician-adjudicated CSV.")
    ap.add_argument("--data", required=True, help="Path to adjudicated CSV (see data/abg_training_template.csv)")
    ap.add_argument("--out", default="artifacts")
    ap.add_argument("--test-size", type=float, default=0.25)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-estimators", type=int, default=300)
    ap.add_argument("--min-rows", type=int, default=MIN_ROWS)
    ap.add_argument("--min-patients", type=int, default=MIN_PATIENTS)
    a = ap.parse_args(argv)
    try:
        meta = train(a.data, a.out, a.test_size, a.seed, a.n_estimators, a.min_rows, a.min_patients)
    except TrainingError as exc:
        print(f"[ABG-AI] Training not performed.\n{exc}", file=sys.stderr)
        return 2
    m = meta["metrics"]
    print(f"Model saved to {Path(a.out) / MODEL_FILE}")
    print(f"Held-out (patient-grouped) accuracy={m['accuracy']:.3f}, balanced accuracy={m['balanced_accuracy']:.3f}")
    print("These are internal results and do NOT establish clinical validity.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
