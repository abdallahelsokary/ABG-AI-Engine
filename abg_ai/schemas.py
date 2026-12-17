"""Pydantic models: validated input and structured outputs."""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from .validation import LIMITS

DISCLAIMER = (
    "Research/educational prototype - NOT a validated medical device. Output requires "
    "interpretation by a qualified clinician in the context of the patient's complete "
    "clinical picture. ML outputs are not diagnoses."
)


class Classification(str, Enum):
    NORMAL = "normal"
    METABOLIC_ACIDOSIS = "metabolic_acidosis"
    METABOLIC_ALKALOSIS = "metabolic_alkalosis"
    RESPIRATORY_ACIDOSIS = "respiratory_acidosis"
    RESPIRATORY_ALKALOSIS = "respiratory_alkalosis"
    MIXED_ACIDOSIS = "mixed_acidosis"
    MIXED_ALKALOSIS = "mixed_alkalosis"
    OTHER_OR_INDETERMINATE = "other_or_indeterminate"


CLASS_LABELS: tuple[str, ...] = tuple(c.value for c in Classification)


class Certainty(str, Enum):
    """CONFIRMED: follows deterministically from the measured values and a stated
    threshold/arithmetic rule. POSSIBLE: depends on an assumed compensation formula,
    acuity, steady state, or additional clinical context."""

    CONFIRMED = "confirmed"
    POSSIBLE = "possible"


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


def _f(name: str, desc: str, required: bool = False):
    lo, hi, unit = LIMITS[name]
    return Field(
        ... if required else None,
        ge=lo,
        le=hi,
        allow_inf_nan=False,
        description=f"{desc} [{unit}]",
    )


class ABGInput(BaseModel):
    """Arterial blood gas input. Assumes an ARTERIAL sample at 37C."""

    model_config = ConfigDict(extra="forbid")

    ph: float = _f("ph", "Arterial pH", True)
    paco2: float = _f("paco2", "Arterial PCO2", True)
    hco3: float = _f("hco3", "Bicarbonate", True)
    pao2: Optional[float] = _f("pao2", "Arterial PO2")
    fio2: Optional[float] = _f("fio2", "Inspired O2 fraction, e.g. 0.4 for 40%")
    sodium: Optional[float] = _f("sodium", "Serum sodium")
    potassium: Optional[float] = _f("potassium", "Serum potassium")
    chloride: Optional[float] = _f("chloride", "Serum chloride")
    albumin: Optional[float] = _f("albumin", "Serum albumin")
    lactate: Optional[float] = _f("lactate", "Lactate")


class Finding(BaseModel):
    code: str
    title: str
    detail: str
    certainty: Certainty
    severity: Severity = Severity.INFO


class Warning_(BaseModel):
    code: str
    severity: Severity
    message: str


class AnalysisResult(BaseModel):
    """Output of the rule-based engine."""

    classification: Classification
    ph_status: str
    summary: str
    findings: list[Finding]
    calculations: dict[str, Optional[float]]
    possible_mixed_disorder: bool
    warnings: list[Warning_]
    missing_parameters: list[str]
    explanation: list[str]
    disclaimer: str = DISCLAIMER


class MLPrediction(BaseModel):
    predicted_label: str
    model_scores: dict[str, float] = Field(
        description="Random-forest vote fractions per class. NOT calibrated probabilities."
    )
    top_score: float
    scores_are_calibrated_probabilities: bool
    score_note: str
    imputed_features: list[str]
    model_version: Optional[str] = None
    trained_at: Optional[str] = None


class HybridResult(BaseModel):
    rule_based: AnalysisResult
    ml_available: bool
    ml_status: str
    ml_prediction: Optional[MLPrediction] = None
    agreement: str = Field(description="agree | disagree | ml_unavailable")
    consistency_checks: list[Warning_]
    warnings: list[Warning_]
    missing_parameters: list[str]
    explanation: list[str]
    requires_clinician_review: bool = True
    disclaimer: str = DISCLAIMER


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[list[dict[str, Any]]] = None
