"""Validation of a user-supplied, clinician-adjudicated training CSV.

This module never generates data. It only inspects a dataset that the user provides.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from abg_ai.schemas import CLASS_LABELS
from abg_ai.validation import FEATURE_COLUMNS, LIMITS, REQUIRED_FEATURES, is_hh_consistent

TEMPLATE_COLUMNS: list[str] = ["patient_id", "label", *FEATURE_COLUMNS]
MIN_ROWS = 200
MIN_PATIENTS = 50
WARN_MIN_PATIENTS_PER_CLASS = 10
NO_DATASET_MESSAGE = (
    "ML training requires a legitimate, de-identified, clinician-adjudicated dataset. "
    "None was provided (or the file contains no rows). The rule-based engine remains fully "
    "functional without a trained model. See data/README.md for the required format."
)


@dataclass
class DatasetReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    n_rows: int = 0
    n_patients: int = 0
    class_counts: dict[str, int] = field(default_factory=dict)
    class_patient_counts: dict[str, int] = field(default_factory=dict)
    missing_by_column: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {"ok": self.ok, **self.__dict__}


def load_csv(path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"patient_id": str, "label": str})


def validate_dataset(df: pd.DataFrame, min_rows: int = MIN_ROWS, min_patients: int = MIN_PATIENTS):
    """Returns (DatasetReport, cleaned DataFrame or None). Never modifies values silently."""
    rep = DatasetReport(n_rows=len(df))
    missing_cols = [c for c in TEMPLATE_COLUMNS if c not in df.columns]
    if missing_cols:
        rep.errors.append(f"Missing required columns: {missing_cols}")
        return rep, None
    extra = [c for c in df.columns if c not in TEMPLATE_COLUMNS]
    if extra:
        rep.warnings.append(f"Unexpected columns will be IGNORED: {extra}. Ensure no patient identifiers are present.")
    if len(df) == 0:
        rep.errors.append("Dataset contains no rows.")
        return rep, None

    d = df[TEMPLATE_COLUMNS].copy()

    # patient ids
    pid = d["patient_id"].astype("string").str.strip()
    bad_pid = int(pid.isna().sum() + (pid == "").sum())
    if bad_pid:
        rep.errors.append(f"{bad_pid} rows have a missing patient_id (required for patient-grouped splitting).")
    d["patient_id"] = pid
    rep.n_patients = int(pid.replace("", pd.NA).dropna().nunique())

    # labels
    lab = d["label"].astype("string").str.strip()
    d["label"] = lab
    n_missing_label = int(lab.isna().sum())
    if n_missing_label:
        rep.errors.append(f"{n_missing_label} rows have a missing label.")
    invalid = sorted(set(lab.dropna().unique()) - set(CLASS_LABELS))
    if invalid:
        n_bad = int(lab.isin(invalid).sum())
        rep.errors.append(f"{n_bad} rows have invalid labels {invalid}. Allowed: {list(CLASS_LABELS)}")

    # numeric features
    for c in FEATURE_COLUMNS:
        raw = d[c]
        num = pd.to_numeric(raw, errors="coerce")
        non_numeric = int((raw.notna() & num.isna()).sum())
        if non_numeric:
            rep.errors.append(f"Column '{c}': {non_numeric} non-numeric values.")
        d[c] = num
        miss = int(num.isna().sum())
        rep.missing_by_column[c] = miss
        if c in REQUIRED_FEATURES and miss:
            rep.errors.append(f"Required feature '{c}' has {miss} missing values.")
        elif miss / len(d) > 0.5:
            rep.warnings.append(f"Optional feature '{c}' is missing in {miss / len(d):.0%} of rows.")
        lo, hi, unit = LIMITS[c]
        out = int(((num < lo) | (num > hi)).sum())
        if out:
            rep.errors.append(f"Column '{c}': {out} values outside physiological limits [{lo}, {hi}] ({unit}).")

    # internal consistency (warning only)
    ok_rows = d[list(REQUIRED_FEATURES)].notna().all(axis=1)
    if ok_rows.any():
        sub = d[ok_rows]
        incons = sum(not is_hh_consistent(r.ph, r.hco3, r.paco2) for r in sub.itertuples())
        if incons:
            rep.warnings.append(f"{incons} rows fail the Henderson-Hasselbalch consistency check (possible data errors).")
    dups = int(d.duplicated().sum())
    if dups:
        rep.warnings.append(f"{dups} fully duplicated rows.")

    # class distribution
    valid_lab = d[d["label"].isin(CLASS_LABELS)]
    rep.class_counts = {k: int(v) for k, v in valid_lab["label"].value_counts().items()}
    rep.class_patient_counts = {k: int(v) for k, v in valid_lab.groupby("label")["patient_id"].nunique().items()}
    absent = [c for c in CLASS_LABELS if c not in rep.class_counts]
    if absent:
        rep.warnings.append(f"Classes with no examples (model cannot predict them): {absent}")
    for c, n in rep.class_patient_counts.items():
        if n < WARN_MIN_PATIENTS_PER_CLASS:
            rep.warnings.append(f"Class '{c}' has only {n} distinct patients; metrics for it will be unreliable.")
    if len(rep.class_counts) < 2:
        rep.errors.append("At least two distinct classes are required.")
    if len(d) < min_rows:
        rep.errors.append(f"Only {len(d)} rows; minimum is {min_rows}.")
    if rep.n_patients < min_patients:
        rep.errors.append(f"Only {rep.n_patients} distinct patients; minimum is {min_patients}.")

    return rep, (d if rep.ok else None)
