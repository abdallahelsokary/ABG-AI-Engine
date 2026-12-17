"""Evaluation utilities for the held-out, patient-grouped test set."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix

from abg_ai.schemas import CLASS_LABELS


def top_label_ece(y_true, y_pred, confidence, n_bins: int = 10) -> float:
    """Expected calibration error of the top-label score (descriptive diagnostic only)."""
    y_true, y_pred, conf = np.asarray(y_true), np.asarray(y_pred), np.asarray(confidence, dtype=float)
    correct = (y_true == y_pred).astype(float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi) if lo > 0 else (conf >= lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(ece)


def evaluate_model(pipeline, X_test, y_test) -> dict[str, Any]:
    proba = pipeline.predict_proba(X_test)
    classes = list(pipeline.classes_)
    y_pred = np.asarray(classes)[proba.argmax(axis=1)]
    labels = list(CLASS_LABELS)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bal = balanced_accuracy_score(y_test, y_pred)
    return {
        "n_test_rows": int(len(y_test)),
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "balanced_accuracy": float(bal),
        "classification_report": classification_report(y_test, y_pred, labels=labels, zero_division=0, output_dict=True),
        "classification_report_text": classification_report(y_test, y_pred, labels=labels, zero_division=0),
        "confusion_matrix_labels": labels,
        "confusion_matrix": confusion_matrix(y_test, y_pred, labels=labels).tolist(),
        "top_label_ece_uncalibrated_scores": top_label_ece(y_test, y_pred, proba.max(axis=1)),
        "note": ("Internal held-out test results only. They do NOT establish clinical validity. Scores are random-forest "
                 "vote fractions, not calibrated probabilities."),
    }
