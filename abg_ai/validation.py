"""Physiological plausibility limits and cross-checks for ABG inputs.

The hard limits below are *plausibility* bounds used to reject data-entry errors
(wrong units, swapped fields). They are deliberately wider than clinical reference
ranges: values outside them are almost certainly erroneous, not merely abnormal.
"""

from __future__ import annotations

import math

# name -> (min, max, unit)
LIMITS: dict[str, tuple[float, float, str]] = {
    "ph": (6.50, 8.00, "pH units"),
    "paco2": (5.0, 200.0, "mmHg"),
    "hco3": (2.0, 60.0, "mmol/L"),
    "pao2": (10.0, 700.0, "mmHg"),
    "fio2": (0.21, 1.0, "fraction (0.21-1.00)"),
    "sodium": (100.0, 180.0, "mmol/L"),
    "potassium": (1.0, 9.0, "mmol/L"),
    "chloride": (60.0, 140.0, "mmol/L"),
    "albumin": (0.5, 6.0, "g/dL"),
    "lactate": (0.0, 30.0, "mmol/L"),
}

REQUIRED_FEATURES: tuple[str, ...] = ("ph", "paco2", "hco3")
OPTIONAL_FEATURES: tuple[str, ...] = (
    "pao2",
    "fio2",
    "sodium",
    "potassium",
    "chloride",
    "albumin",
    "lactate",
)
FEATURE_COLUMNS: tuple[str, ...] = REQUIRED_FEATURES + OPTIONAL_FEATURES

# Henderson-Hasselbalch constants (pK 6.1; CO2 solubility 0.0307 mmol/L/mmHg at 37C)
_PK = 6.1
_SOLUBILITY = 0.0307

# Tolerance for internal-consistency check between measured and calculated pH.
HH_TOLERANCE = 0.06


def henderson_hasselbalch_ph(hco3: float, paco2: float) -> float:
    """pH calculated from HCO3- (mmol/L) and PaCO2 (mmHg)."""
    return _PK + math.log10(hco3 / (_SOLUBILITY * paco2))


def hh_discrepancy(ph: float, hco3: float, paco2: float) -> float:
    """Measured pH minus calculated pH (signed)."""
    return ph - henderson_hasselbalch_ph(hco3, paco2)


def is_hh_consistent(ph: float, hco3: float, paco2: float) -> bool:
    return abs(hh_discrepancy(ph, hco3, paco2)) <= HH_TOLERANCE


def limit_message(name: str) -> str:
    lo, hi, unit = LIMITS[name]
    return f"{name} must be between {lo} and {hi} ({unit})"
