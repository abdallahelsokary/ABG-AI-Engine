"""Pipeline PLUMBING tests.

The CSVs below are generated in a pytest temp directory from pure random noise with arbitrary labels.
They contain no clinical information, are never written into the repository, and exist ONLY to exercise
validation, grouped splitting, serialization and prediction code paths. No metric from them means anything.
"""
import json

import numpy as np
import pandas as pd
import pytest

from abg_ai import HybridEngine
from abg_ai.schemas import CLASS_LABELS
from abg_ai.validation import FEATURE_COLUMNS, LIMITS
from training.dataset import TEMPLATE_COLUMNS, load_csv, validate_dataset
from training.predict import ABGPredictor, ModelNotAvailableError
from training.train import TrainingError, grouped_split, main, train


def noise_frame(n_patients=80, rows_per=5, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_patients):
        for _ in range(rows_per):
            r = {"patient_id": f"P{p}", "label": CLASS_LABELS[int(rng.integers(0, 8))]}
            for c in FEATURE_COLUMNS:
                lo, hi, _ = LIMITS[c]
                r[c] = float(rng.uniform(lo, hi))
            rows.append(r)
    return pd.DataFrame(rows, columns=TEMPLATE_COLUMNS)


def test_template_is_header_only_and_has_correct_columns():
    df = pd.read_csv("data/abg_training_template.csv")
    assert list(df.columns) == TEMPLATE_COLUMNS and len(df) == 0


def test_no_dataset_gives_clear_message(tmp_path, capsys):
    assert main(["--data", str(tmp_path / "missing.csv"), "--out", str(tmp_path)]) == 2
    assert "legitimate" in capsys.readouterr().err
    assert main(["--data", "data/abg_training_template.csv", "--out", str(tmp_path)]) == 2


def test_validation_catches_invalid_labels_missing_and_range():
    df = noise_frame()
    df.loc[0, "label"] = "not_a_class"
    df.loc[1, "ph"] = np.nan
    df.loc[2, "paco2"] = 999
    df.loc[3, "patient_id"] = ""
    rep, clean = validate_dataset(df)
    text = " ".join(rep.errors)
    assert clean is None and not rep.ok
    assert "invalid labels" in text and "missing values" in text and "outside physiological" in text and "patient_id" in text


def test_validation_class_distribution_and_small_data():
    rep, _ = validate_dataset(noise_frame(n_patients=10, rows_per=2))
    assert any("Only" in e for e in rep.errors)
    rep2, clean = validate_dataset(noise_frame())
    assert rep2.ok and clean is not None and sum(rep2.class_counts.values()) == 400


def test_grouped_split_has_no_patient_leakage():
    _, clean = validate_dataset(noise_frame())
    tr, te = grouped_split(clean, 0.25, seed=1)
    assert not set(tr.patient_id) & set(te.patient_id) and len(te) > 0


def test_train_predict_roundtrip_and_hybrid(tmp_path):
    csv = tmp_path / "noise.csv"
    noise_frame().to_csv(csv, index=False)
    meta = train(csv, tmp_path / "art", n_estimators=20)
    assert meta["calibrated"] is False and meta["clinically_validated"] is False
    assert meta["split"]["patient_overlap"] == 0
    for k in ("accuracy", "balanced_accuracy", "classification_report", "confusion_matrix"):
        assert k in meta["metrics"]
    assert (tmp_path / "art" / "abg_rf_model.joblib").exists()
    assert json.loads((tmp_path / "art" / "abg_model_metadata.json").read_text())["model_sha256"]

    pred = ABGPredictor.load(tmp_path / "art").predict({"ph": 7.3, "paco2": 30, "hco3": 14})
    assert pred.scores_are_calibrated_probabilities is False and "NOT calibrated" in pred.score_note
    assert set(pred.imputed_features) == {"pao2", "fio2", "sodium", "potassium", "chloride", "albumin", "lactate"}
    assert sum(pred.model_scores.values()) == pytest.approx(1.0, abs=0.01)

    res = HybridEngine.from_model_dir(tmp_path / "art").analyze({"ph": 7.3, "paco2": 30, "hco3": 14})
    assert res.ml_available and res.agreement in ("agree", "disagree")
    with pytest.raises(ValueError):
        ABGPredictor.load(tmp_path / "art").predict({"ph": 7.3})


def test_tampered_model_refused(tmp_path):
    csv = tmp_path / "noise.csv"
    noise_frame().to_csv(csv, index=False)
    train(csv, tmp_path / "art", n_estimators=5)
    with open(tmp_path / "art" / "abg_rf_model.joblib", "ab") as fh:
        fh.write(b"x")
    with pytest.raises(ModelNotAvailableError):
        ABGPredictor.load(tmp_path / "art")


def test_train_rejects_invalid_dataset(tmp_path):
    df = noise_frame()
    df["label"] = "bogus"
    df.to_csv(tmp_path / "bad.csv", index=False)
    with pytest.raises(TrainingError):
        train(tmp_path / "bad.csv", tmp_path / "art")
