"""Hybrid engine: rule-based interpretation + optional ML prediction + consistency checks.

Design principle: the rule-based result is ALWAYS the primary interpretation. The ML
output is an adjunct and can never suppress, downgrade or replace a rule-based warning.
Any disagreement is reported explicitly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Optional, Protocol, Union

from .engine import analyze
from .schemas import (ABGInput, Classification, HybridResult, MLPrediction, Severity, Warning_)

LOW_SCORE_THRESHOLD = 0.50
MANY_IMPUTED = 3


class PredictorProtocol(Protocol):
    def predict(self, sample: Mapping[str, Any]) -> MLPrediction: ...
    def info(self) -> dict[str, Any]: ...


def load_predictor(model_dir: Optional[Union[str, Path]] = None) -> tuple[Optional[PredictorProtocol], str]:
    """Try to load a trained model. Never raises: returns (predictor|None, status message)."""
    try:
        from training.predict import ABGPredictor, ModelNotAvailableError
    except Exception as exc:  # scikit-learn/pandas/joblib not installed
        return None, f"ML dependencies unavailable ({type(exc).__name__}); running rule-based engine only."
    try:
        return ABGPredictor.load(model_dir), "ML model loaded."
    except ModelNotAvailableError as exc:
        return None, f"{exc} Running rule-based engine only."
    except Exception as exc:
        return None, f"ML model could not be loaded ({type(exc).__name__}); running rule-based engine only."


class HybridEngine:
    def __init__(self, predictor: Optional[PredictorProtocol] = None, status: Optional[str] = None):
        self.predictor = predictor
        if status is not None:
            self.ml_status = status
        else:
            self.ml_status = "ML model loaded." if predictor else "No ML model configured; rule-based engine only."

    @classmethod
    def from_model_dir(cls, model_dir: Optional[Union[str, Path]] = None) -> "HybridEngine":
        p, status = load_predictor(model_dir)
        return cls(p, status)

    @property
    def ml_available(self) -> bool:
        return self.predictor is not None

    def analyze(self, sample: Union[ABGInput, Mapping[str, Any]]) -> HybridResult:
        s = sample if isinstance(sample, ABGInput) else ABGInput(**dict(sample))
        rule = analyze(s)
        warnings = list(rule.warnings)
        checks: list[Warning_] = []
        expl = ["Rule-based interpretation is the primary result."] + list(rule.explanation)

        ml: Optional[MLPrediction] = None
        agreement = "ml_unavailable"
        status = self.ml_status
        if self.predictor is not None:
            try:
                ml = self.predictor.predict(s.model_dump())
            except Exception as exc:
                status = f"ML prediction failed ({type(exc).__name__}); rule-based result only."
                checks.append(Warning_(code="ML_FAILED", severity=Severity.WARNING, message=status))

        if ml is not None:
            agreement = "agree" if ml.predicted_label == rule.classification.value else "disagree"
            expl.append(f"ML engine predicted '{ml.predicted_label}' (model score {ml.top_score:.2f}; NOT a calibrated "
                        f"probability). Agreement with rules: {agreement}.")
            if agreement == "disagree":
                checks.append(Warning_(code="ML_RULE_DISAGREEMENT", severity=Severity.WARNING,
                                       message=f"ML predicts '{ml.predicted_label}' but rules classify "
                                               f"'{rule.classification.value}'. Rule-based result retained as primary; "
                                               "clinician review required."))
            serious = [w for w in rule.warnings if w.severity == Severity.CRITICAL]
            if ml.predicted_label == Classification.NORMAL.value and (serious or rule.classification != Classification.NORMAL):
                checks.append(Warning_(code="ML_NORMAL_CONTRADICTS_RULES", severity=Severity.CRITICAL if serious else Severity.WARNING,
                                       message="ML predicts 'normal' although the rule engine found an abnormality or warning. "
                                               "The ML output does not override rule-based warnings."))
            if ml.top_score < LOW_SCORE_THRESHOLD:
                checks.append(Warning_(code="ML_LOW_SCORE", severity=Severity.INFO,
                                       message=f"Top model score {ml.top_score:.2f} is low (uncalibrated vote fraction); "
                                               "treat the ML class as weak evidence."))
            if len(ml.imputed_features) >= MANY_IMPUTED:
                checks.append(Warning_(code="ML_MANY_IMPUTED", severity=Severity.WARNING,
                                       message=f"{len(ml.imputed_features)} features were imputed by the model "
                                               f"({', '.join(ml.imputed_features)}); ML output is less reliable."))
            if any(w.code == "HH_INCONSISTENT" for w in rule.warnings):
                checks.append(Warning_(code="ML_INPUT_INCONSISTENT", severity=Severity.WARNING,
                                       message="Inputs failed the Henderson-Hasselbalch consistency check; ML output is not interpretable."))
        else:
            expl.append(f"ML engine: {status}")

        return HybridResult(
            rule_based=rule, ml_available=ml is not None, ml_status=status, ml_prediction=ml,
            agreement=agreement, consistency_checks=checks, warnings=warnings + checks,
            missing_parameters=rule.missing_parameters, explanation=expl,
        )
