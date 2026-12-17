"""Rule-based ABG engine: orchestrates the transparent rules in clinical_rules.py."""

from __future__ import annotations

from typing import Any, Mapping, Union

from . import clinical_rules as cr
from .schemas import (ABGInput, AnalysisResult, Certainty, Classification, Finding,
                      Severity, Warning_)
from .validation import OPTIONAL_FEATURES, henderson_hasselbalch_ph

_MISSING_CONSEQUENCE = {
    "pao2": "PaO2 missing: oxygenation not assessed.",
    "fio2": "FiO2 missing: PaO2/FiO2 not calculated (room air is not assumed).",
    "sodium": "Sodium missing: anion gap, albumin-corrected AG and delta ratio not calculated.",
    "chloride": "Chloride missing: anion gap, albumin-corrected AG and delta ratio not calculated.",
    "potassium": "Potassium missing: potassium not assessed.",
    "albumin": "Albumin missing: AG (if calculable) is not albumin-corrected.",
    "lactate": "Lactate missing: lactate not assessed.",
}


def _coerce(sample: Union[ABGInput, Mapping[str, Any]]) -> ABGInput:
    return sample if isinstance(sample, ABGInput) else ABGInput(**dict(sample))


def analyze(sample: Union[ABGInput, Mapping[str, Any]]) -> AnalysisResult:
    """Interpret one ABG. Raises pydantic.ValidationError for invalid input."""
    s = _coerce(sample)
    findings: list[Finding] = []
    expl: list[str] = []
    calcs: dict[str, Any] = {}

    status = cr.ph_status(s.ph)
    expl.append(f"Step 1 - pH {s.ph:.2f}: {status} (reference {cr.PH_LOW}-{cr.PH_HIGH}).")
    calcs["henderson_hasselbalch_ph"] = round(henderson_hasselbalch_ph(s.hco3, s.paco2), 2)

    inconsistency = cr.data_consistency_finding(s.ph, s.paco2, s.hco3)
    if inconsistency:
        findings.append(inconsistency)

    cls, summary, extra = cr.classify_primary(s.ph, s.paco2, s.hco3)
    findings.extend(extra)
    expl.append(f"Step 2 - PaCO2 {s.paco2:.1f} mmHg (ref {cr.PACO2_LOW:.0f}-{cr.PACO2_HIGH:.0f}), HCO3 {s.hco3:.1f} mmol/L "
                f"(ref {cr.HCO3_LOW:.0f}-{cr.HCO3_HIGH:.0f}). {summary}")

    # Step 3 - compensation / mixed-disorder checks
    C = Classification
    comp: list[Finding] = []
    if cls in (C.METABOLIC_ACIDOSIS, C.MIXED_ACIDOSIS) or (cls == C.OTHER_OR_INDETERMINATE and s.hco3 < cr.HCO3_LOW):
        comp = cr.assess_metabolic_acidosis_compensation(s.paco2, s.hco3)
        lo, hi = cr.expected_paco2_winters(s.hco3)
        calcs.update(winters_expected_paco2_low=round(lo, 1), winters_expected_paco2_high=round(hi, 1))
    elif cls in (C.METABOLIC_ALKALOSIS, C.MIXED_ALKALOSIS) or (cls == C.OTHER_OR_INDETERMINATE and s.hco3 > cr.HCO3_HIGH):
        comp = cr.assess_metabolic_alkalosis_compensation(s.paco2, s.hco3)
        lo, hi = cr.expected_paco2_metabolic_alkalosis(s.hco3)
        calcs.update(metalk_expected_paco2_low=round(lo, 1), metalk_expected_paco2_high=round(hi, 1))
    elif cls == C.RESPIRATORY_ACIDOSIS:
        comp = cr.assess_respiratory_compensation(s.paco2, s.hco3, acidosis=True)
    elif cls == C.RESPIRATORY_ALKALOSIS:
        comp = cr.assess_respiratory_compensation(s.paco2, s.hco3, acidosis=False)
    findings.extend(comp)
    expl.append("Step 3 - Compensation: " + (" ".join(f.title + "." for f in comp) if comp else "not applicable for this pattern."))

    # Step 4 - anion gap
    ag_normal = None
    calcs.update(anion_gap=None, albumin_corrected_anion_gap=None, delta_ratio=None)
    if s.sodium is not None and s.chloride is not None:
        ag_calc, ag_findings, ag_expl = cr.assess_anion_gap(s.sodium, s.chloride, s.hco3, s.albumin)
        calcs.update(ag_calc)
        findings.extend(ag_findings)
        used = ag_calc["albumin_corrected_anion_gap"] if ag_calc["albumin_corrected_anion_gap"] is not None else ag_calc["anion_gap"]
        ag_normal = used <= cr.AG_UPPER_REF
        expl.append("Step 4 - " + " ".join(ag_expl))
    else:
        expl.append("Step 4 - Anion gap not calculated (sodium and chloride both required).")

    # Step 5 - oxygenation
    pf, ox_findings, ox_expl = cr.assess_oxygenation(s.pao2, s.fio2)
    calcs["pao2_fio2_ratio"] = round(pf, 0) if pf is not None else None
    findings.extend(ox_findings)
    expl.append("Step 5 - Oxygenation: " + (" ".join(ox_expl) if ox_expl else "not assessed (PaO2 not provided)."))

    # Step 6 - lactate and electrolytes
    if s.lactate is not None:
        findings.extend(cr.assess_lactate(s.lactate, s.ph, s.hco3))
    findings.extend(cr.assess_electrolytes(s.sodium, s.potassium, s.chloride, s.hco3, ag_normal))
    expl.append("Step 6 - Lactate/electrolytes: " + ("assessed where provided." if any(
        v is not None for v in (s.lactate, s.potassium, s.sodium, s.chloride)) else "none provided."))

    # Critical pH
    warnings: list[Warning_] = []
    if s.ph < cr.PH_CRITICAL[0] or s.ph > cr.PH_CRITICAL[1]:
        warnings.append(Warning_(code="PH_CRITICAL", severity=Severity.CRITICAL,
                                 message=f"Critical pH {s.ph:.2f} (outside {cr.PH_CRITICAL[0]}-{cr.PH_CRITICAL[1]})."))

    for f in findings:
        if f.severity in (Severity.WARNING, Severity.CRITICAL):
            warnings.append(Warning_(code=f.code, severity=f.severity, message=f.title))

    missing = [n for n in OPTIONAL_FEATURES if getattr(s, n) is None]
    for n in missing:
        expl.append(_MISSING_CONSEQUENCE[n])

    mixed = cls in (C.MIXED_ACIDOSIS, C.MIXED_ALKALOSIS) or any(
        f.code.startswith("MIXED_") or f.code == "NORMAL_PH_OPPOSING_PROCESSES" for f in findings)

    return AnalysisResult(
        classification=cls, ph_status=status,
        summary=f"{summary} (pH {s.ph:.2f}, PaCO2 {s.paco2:.1f}, HCO3 {s.hco3:.1f})",
        findings=findings, calculations=calcs, possible_mixed_disorder=mixed,
        warnings=warnings, missing_parameters=missing, explanation=expl,
    )
