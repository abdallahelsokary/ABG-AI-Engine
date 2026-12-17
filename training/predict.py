"""Separate ML prediction module. Loads a trained artifact and scores one ABG."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping, Optional, Union

import joblib
import numpy as np
import pandas as pd

from abg_ai.schemas import MLPrediction
from abg_ai.validation import FEATURE_COLUMNS, REQUIRED_FEATURES

MODEL_FILE = "abg_rf_model.joblib"
META_FILE = "abg_model_metadata.json"
DEFAULT_DIR = Path(__file__).resolve().parents[1] / "artifacts"

SCORE_NOTE = ("Scores are random-forest vote fractions across trees. They are NOT calibrated probabilities and do not "
              "estimate the likelihood that the prediction is correct.")


class ModelNotAvailableError(RuntimeError):
    pass


def resolve_dir(model_dir: Optional[Union[str, Path]] = None) -> Path:
    return Path(model_dir or os.environ.get("ABG_MODEL_DIR") or DEFAULT_DIR)


class ABGPredictor:
    def __init__(self, pipeline, metadata: dict[str, Any]):
        self.pipeline = pipeline
        self.metadata = metadata

    @classmethod
    def load(cls, model_dir: Optional[Union[str, Path]] = None) -> "ABGPredictor":
        d = resolve_dir(model_dir)
        mp, jp = d / MODEL_FILE, d / META_FILE
        if not mp.exists() or not jp.exists():
            raise ModelNotAvailableError(
                f"No trained model found in '{d}'. ML training requires a legitimate clinician-adjudicated dataset "
                "(see data/README.md).")
        meta = json.loads(jp.read_text(encoding="utf-8"))
        h = hashlib.sha256(mp.read_bytes()).hexdigest()
        if meta.get("model_sha256") and meta["model_sha256"] != h:
            raise ModelNotAvailableError("Model file does not match its metadata checksum; refusing to load.")
        # SECURITY: joblib/pickle can execute code. Only load artifacts you trained or fully trust.
        return cls(joblib.load(mp), meta)

    def info(self) -> dict[str, Any]:
        m = self.metadata
        return {k: m.get(k) for k in ("project_version", "trained_at", "model_type", "feature_columns",
                                       "classes_in_training", "split", "metrics", "calibrated",
                                       "clinically_validated", "sklearn_version", "notice")}

    def predict(self, sample: Mapping[str, Any]) -> MLPrediction:
        row = {c: (np.nan if sample.get(c) is None else float(sample[c])) for c in FEATURE_COLUMNS}
        missing_req = [c for c in REQUIRED_FEATURES if np.isnan(row[c])]
        if missing_req:
            raise ValueError(f"Required features missing: {missing_req}")
        X = pd.DataFrame([row], columns=list(FEATURE_COLUMNS))
        proba = self.pipeline.predict_proba(X)[0]
        classes = [str(c) for c in self.pipeline.classes_]
        scores = {c: round(float(p), 4) for c, p in zip(classes, proba)}
        top = int(np.argmax(proba))
        return MLPrediction(
            predicted_label=classes[top], model_scores=scores, top_score=round(float(proba[top]), 4),
            scores_are_calibrated_probabilities=bool(self.metadata.get("calibrated", False)),
            score_note=SCORE_NOTE, imputed_features=[c for c in FEATURE_COLUMNS if np.isnan(row[c])],
            model_version=self.metadata.get("project_version"), trained_at=self.metadata.get("trained_at"))


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Score one ABG with a trained model (JSON on the command line).")
    ap.add_argument("--json", required=True, help='e.g. \'{"ph":7.3,"paco2":30,"hco3":15}\'')
    ap.add_argument("--model-dir", default=None)
    a = ap.parse_args(argv)
    try:
        pred = ABGPredictor.load(a.model_dir).predict(json.loads(a.json))
    except ModelNotAvailableError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(pred.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
