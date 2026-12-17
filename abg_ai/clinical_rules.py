"""Transparent clinical rules for ABG interpretation.

Every threshold and formula is a named constant with a reference in the comment.
Compensation coefficients are population-derived approximations (see
docs/CLINICAL_LOGIC.md for limitations). References were cited from the author's
knowledge and MUST be verified against the primary sources before any formal
publication or clinical use.

References
----------
[1] Berend K, de Vries APJ, Gans ROB. Physiological approach to assessment of
    acid-base disturbances. N Engl J Med 2014;371:1434-45.
[2] Kraut JA, Madias NE. Serum anion gap: its uses and limitations in clinical
    medicine. Clin J Am Soc Nephrol 2007;2:162-74.
[3] Albert MS, Dell RB, Winters RW. Quantitative displacement of acid-base
    equilibrium in metabolic acidosis. Ann Intern Med 1967;66:312-22 (Winter's formula).
[4] Galla JH. Metabolic alkalosis. J Am Soc Nephrol 2000;11:369-75.
[5] Adrogue HJ, Madias NE. Management of life-threatening acid-base disorders.
    N Engl J Med 1998;338:26-34 and 107-11 (acute/chronic respiratory compensation).
[6] Figge J, Jabor A, Kazda A, Fencl V. Anion gap and hypoproteinemia.
    Crit Care Med 1998;26:1807-10 (albumin correction, 2.5 mmol/L per g/dL).
[7] Rastegar A. Use of the dAG/dHCO3 ratio in the diagnosis of mixed acid-base
    disorders. J Am Soc Nephrol 2007;18:2429-31 (delta ratio).
[8] ARDS Definition Task Force. Acute respiratory distress syndrome: the Berlin
    Definition. JAMA 2012;307:2526-33 (PaO2/FiO2 bands).
[9] Evans L, et al. Surviving Sepsis Campaign guidelines 2021. Crit Care Med
    2021;49:e1063-143 (lactate > 2 mmol/L).
"""

from __future__ import annotations

from typing import Optional

from .schemas import Certainty, Classification, Finding, Severity
from .validation import is_hh_consistent

C, P = Certainty, Severity

# ---- Reference ranges (adult, sea level, 37C; laboratory ranges may differ) ----
PH_LOW, PH_HIGH = 7.35, 7.45          # [1]
PACO2_LOW, PACO2_HIGH = 35.0, 45.0    # mmHg [1]
HCO3_LOW, HCO3_HIGH = 22.0, 26.0      # mmol/L [1]
PACO2_REF, HCO3_REF = 40.0, 24.0

# ---- Compensation parameters ----
WINTERS_SLOPE, WINTERS_INTERCEPT, WINTERS_TOL = 1.5, 8.0, 2.0   # [3]
METALK_SLOPE, METALK_TOL = 0.7, 5.0                              # [4]
RESP_ACID_ACUTE, RESP_ACID_CHRONIC = 1.0, 3.5   # HCO3 rise per 10 mmHg PaCO2 rise [5]
RESP_ALK_ACUTE, RESP_ALK_CHRONIC = 2.0, 4.0     # HCO3 fall per 10 mmHg PaCO2 fall [5]
RESP_HCO3_TOL = 2.0                              # mmol/L tolerance (author's choice)

# ---- Anion gap ----
AG_UPPER_REF = 12.0     # Na - (Cl + HCO3), no K; lab-dependent [2]
AG_LOW_SUSPICIOUS = 3.0
AG_HIGH_WARNING = 20.0  # [2]
ALBUMIN_REF = 4.0       # g/dL
ALBUMIN_FACTOR = 2.5    # mmol/L AG per g/dL albumin [6]

# ---- Oxygenation / lactate / electrolytes ----
HYPOXEMIA_PAO2, SEVERE_HYPOXEMIA_PAO2 = 60.0, 40.0
LACTATE_UPPER, LACTATE_MARKED = 2.0, 4.0  # [9]
NA_RANGE, K_RANGE, CL_RANGE = (135.0, 145.0), (3.5, 5.0), (98.0, 107.0)
K_CRITICAL = (3.0, 6.0)
PH_CRITICAL = (7.20, 7.60)


def ph_status(ph: float) -> str:
    if ph < PH_LOW:
        return "acidemia"
    if ph > PH_HIGH:
        return "alkalemia"
    return "normal pH"


# ------------------------------ formulas ------------------------------
def expected_paco2_winters(hco3: float) -> tuple[float, float]:
    c = WINTERS_SLOPE * hco3 + WINTERS_INTERCEPT
    return c - WINTERS_TOL, c + WINTERS_TOL


def expected_paco2_metabolic_alkalosis(hco3: float) -> tuple[float, float]:
    c = PACO2_REF + METALK_SLOPE * (hco3 - HCO3_REF)
    return c - METALK_TOL, c + METALK_TOL


def expected_hco3_respiratory(paco2: float, acidosis: bool) -> tuple[float, float]:
    """(acute, chronic) expected HCO3 for a primary respiratory disorder."""
    if acidosis:
        d = (paco2 - PACO2_REF) / 10.0
        return HCO3_REF + RESP_ACID_ACUTE * d, HCO3_REF + RESP_ACID_CHRONIC * d
    d = (PACO2_REF - paco2) / 10.0
    return HCO3_REF - RESP_ALK_ACUTE * d, HCO3_REF - RESP_ALK_CHRONIC * d


def anion_gap(sodium: float, chloride: float, hco3: float) -> float:
    return sodium - (chloride + hco3)


def corrected_anion_gap(ag: float, albumin_g_dl: float) -> float:
    return ag + ALBUMIN_FACTOR * (ALBUMIN_REF - albumin_g_dl)


def delta_ratio(ag: float, hco3: float) -> Optional[float]:
    """(AG - 12) / (24 - HCO3). Only defined when HCO3 < 24 and AG > 12."""
    if hco3 >= HCO3_REF or ag <= AG_UPPER_REF:
        return None
    return (ag - AG_UPPER_REF) / (HCO3_REF - hco3)


def pao2_fio2_ratio(pao2: float, fio2: float) -> float:
    return pao2 / fio2


# ------------------------- primary classification -------------------------
def classify_primary(ph: float, paco2: float, hco3: float) -> tuple[Classification, str, list[Finding]]:
    """Threshold-based primary classification (pH direction + concordant process)."""
    met_ac, met_alk = hco3 < HCO3_LOW, hco3 > HCO3_HIGH
    res_ac, res_alk = paco2 > PACO2_HIGH, paco2 < PACO2_LOW
    status = ph_status(ph)
    f: list[Finding] = []

    if status == "acidemia":
        if met_ac and res_ac:
            return (Classification.MIXED_ACIDOSIS,
                    "Acidemia with low HCO3 and high PaCO2: combined metabolic and respiratory acidosis.", f)
        if met_ac:
            return Classification.METABOLIC_ACIDOSIS, "Acidemia with low HCO3: metabolic acidosis.", f
        if res_ac:
            return Classification.RESPIRATORY_ACIDOSIS, "Acidemia with high PaCO2: respiratory acidosis.", f
        f.append(Finding(code="ACIDEMIA_NO_MATCHING_PROCESS", title="Acidemia without a concordant abnormal HCO3/PaCO2",
                         detail="pH is low but neither HCO3 (<22) nor PaCO2 (>45) is abnormal in the acidotic direction. "
                                "Consider borderline values, rounding, or a data/sample problem.",
                         certainty=C.POSSIBLE, severity=P.WARNING))
        return Classification.OTHER_OR_INDETERMINATE, "Acidemia without a clearly matching primary process.", f

    if status == "alkalemia":
        if met_alk and res_alk:
            return (Classification.MIXED_ALKALOSIS,
                    "Alkalemia with high HCO3 and low PaCO2: combined metabolic and respiratory alkalosis.", f)
        if met_alk:
            return Classification.METABOLIC_ALKALOSIS, "Alkalemia with high HCO3: metabolic alkalosis.", f
        if res_alk:
            return Classification.RESPIRATORY_ALKALOSIS, "Alkalemia with low PaCO2: respiratory alkalosis.", f
        f.append(Finding(code="ALKALEMIA_NO_MATCHING_PROCESS", title="Alkalemia without a concordant abnormal HCO3/PaCO2",
                         detail="pH is high but neither HCO3 (>26) nor PaCO2 (<35) is abnormal in the alkalotic direction. "
                                "Consider borderline values, rounding, or a data/sample problem.",
                         certainty=C.POSSIBLE, severity=P.WARNING))
        return Classification.OTHER_OR_INDETERMINATE, "Alkalemia without a clearly matching primary process.", f

    # normal pH
    if not (met_ac or met_alk or res_ac or res_alk):
        return Classification.NORMAL, "pH, PaCO2 and HCO3 are all within reference ranges.", f

    processes = [n for n, on in (("low HCO3", met_ac), ("high HCO3", met_alk),
                                  ("high PaCO2", res_ac), ("low PaCO2", res_alk)) if on]
    if (met_ac and res_ac) or (met_alk and res_alk):
        f.append(Finding(code="NORMAL_PH_CONCORDANT_PROCESSES", title="Normal pH with two same-direction processes",
                         detail="Normal pH is physiologically unexpected when HCO3 and PaCO2 both push pH the same "
                                "way. Re-check the sample, units and pH measurement.",
                         certainty=C.POSSIBLE, severity=P.WARNING))
    elif (met_ac and res_alk) or (met_alk and res_ac):
        f.append(Finding(code="NORMAL_PH_OPPOSING_PROCESSES", title="Normal pH with opposing processes",
                         detail="Opposing metabolic and respiratory abnormalities offset each other. This may be a "
                                "near-fully compensated single disorder (e.g. chronic respiratory alkalosis, or a compensated "
                                "metabolic acidosis) or a true mixed disorder (e.g. metabolic acidosis + respiratory alkalosis). "
                                "These cannot be separated from a single ABG; clinical context is required.",
                         certainty=C.POSSIBLE, severity=P.WARNING))
    return (Classification.OTHER_OR_INDETERMINATE,
            f"Normal pH with abnormal values ({', '.join(processes)}): compensated or mixed disorder possible; indeterminate "
            "from the numbers alone.", f)


# ----------------------------- compensation -----------------------------
def assess_metabolic_acidosis_compensation(paco2: float, hco3: float) -> list[Finding]:
    lo, hi = expected_paco2_winters(hco3)
    base = (f"Winter's formula: expected PaCO2 = 1.5 x HCO3 + 8 (+/-2) = {lo:.1f}-{hi:.1f} mmHg; measured {paco2:.1f}. "
            "Assumes steady state (respiratory compensation takes ~12-24 h) and is least reliable at extreme HCO3 values.")
    if paco2 > hi:
        return [Finding(code="MIXED_MAC_RAC_POSSIBLE", title="PaCO2 above Winter's range: inadequate respiratory compensation",
                        detail=base + " Possible concurrent respiratory acidosis (ventilatory failure/fatigue), or early "
                                      "metabolic acidosis not yet compensated.",
                        certainty=C.POSSIBLE, severity=P.WARNING)]
    if paco2 < lo:
        return [Finding(code="MIXED_MAC_RAL_POSSIBLE", title="PaCO2 below Winter's range: excess hyperventilation",
                        detail=base + " Possible concurrent respiratory alkalosis (e.g. sepsis, salicylate, pain, hypoxemia).",
                        certainty=C.POSSIBLE, severity=P.WARNING)]
    return [Finding(code="MAC_COMPENSATION_APPROPRIATE", title="Respiratory compensation appropriate for metabolic acidosis",
                    detail=base + " PaCO2 is within the expected range.", certainty=C.POSSIBLE)]


def assess_metabolic_alkalosis_compensation(paco2: float, hco3: float) -> list[Finding]:
    lo, hi = expected_paco2_metabolic_alkalosis(hco3)
    base = (f"Expected PaCO2 = 40 + 0.7 x (HCO3 - 24) (+/-5) = {lo:.1f}-{hi:.1f} mmHg; measured {paco2:.1f}. "
            "Respiratory compensation to metabolic alkalosis is variable and limited (hypoxemic drive), so this check has "
            "low specificity.")
    if paco2 > hi:
        return [Finding(code="MIXED_MALK_RAC_POSSIBLE", title="PaCO2 above expected range for metabolic alkalosis",
                        detail=base + " Possible concurrent respiratory acidosis.", certainty=C.POSSIBLE, severity=P.WARNING)]
    if paco2 < lo:
        return [Finding(code="MIXED_MALK_RAL_POSSIBLE", title="PaCO2 below expected range for metabolic alkalosis",
                        detail=base + " Possible concurrent respiratory alkalosis.", certainty=C.POSSIBLE, severity=P.WARNING)]
    return [Finding(code="MALK_COMPENSATION_APPROPRIATE", title="PaCO2 consistent with compensation for metabolic alkalosis",
                    detail=base, certainty=C.POSSIBLE)]


def assess_respiratory_compensation(paco2: float, hco3: float, acidosis: bool) -> list[Finding]:
    acute, chronic = expected_hco3_respiratory(paco2, acidosis)
    sign = 1.0 if acidosis else -1.0
    shift = sign * (hco3 - HCO3_REF)            # observed HCO3 shift in compensating direction
    a_s, c_s = sign * (acute - HCO3_REF), sign * (chronic - HCO3_REF)
    mid, tol = (a_s + c_s) / 2.0, RESP_HCO3_TOL
    name = "acidosis" if acidosis else "alkalosis"
    base = (f"Expected HCO3 for respiratory {name}: acute {acute:.1f}, chronic {chronic:.1f} mmol/L; measured {hco3:.1f}. "
            "Acute/chronic discrimination from one ABG is unreliable; use history, baseline values and pH trend.")
    opp, same = ("metabolic acidosis", "metabolic alkalosis") if acidosis else ("metabolic alkalosis", "metabolic acidosis")
    if shift < a_s - tol:
        return [Finding(code="MIXED_RESP_PLUS_OPPOSING_METABOLIC", title=f"HCO3 lower than expected for acute respiratory {name}",
                        detail=base + f" Possible concurrent {opp}.", certainty=C.POSSIBLE, severity=P.WARNING)]
    if shift > c_s + tol:
        return [Finding(code="MIXED_RESP_PLUS_COMPENSATING_METABOLIC", title=f"HCO3 higher than expected for chronic respiratory {name}",
                        detail=base + f" Possible concurrent {same}.", certainty=C.POSSIBLE, severity=P.WARNING)]
    if (c_s - a_s) < 2 * tol:
        return [Finding(code="RESP_ACUITY_INDETERMINATE", title="Acute vs chronic cannot be distinguished at this PaCO2",
                        detail=base + " The expected acute and chronic HCO3 ranges overlap at this degree of PaCO2 deviation.",
                        certainty=C.POSSIBLE)]
    if abs(shift - a_s) <= tol and shift <= mid:
        return [Finding(code="RESP_ACUTE_PATTERN", title=f"Pattern consistent with acute respiratory {name}",
                        detail=base, certainty=C.POSSIBLE)]
    if abs(shift - c_s) <= tol and shift > mid:
        return [Finding(code="RESP_CHRONIC_PATTERN", title=f"Pattern consistent with chronic (compensated) respiratory {name}",
                        detail=base, certainty=C.POSSIBLE)]
    return [Finding(code="RESP_INTERMEDIATE_PATTERN", title=f"Intermediate pattern: subacute or acute-on-chronic respiratory {name}",
                    detail=base, certainty=C.POSSIBLE)]


# ------------------------------ anion gap ------------------------------
def assess_anion_gap(sodium: float, chloride: float, hco3: float, albumin: Optional[float]):
    """Returns (calculations, findings, explanation lines)."""
    ag = anion_gap(sodium, chloride, hco3)
    calc: dict[str, Optional[float]] = {"anion_gap": round(ag, 1), "albumin_corrected_anion_gap": None, "delta_ratio": None}
    findings: list[Finding] = []
    expl = [f"Anion gap = Na - (Cl + HCO3) = {ag:.1f} mmol/L (reference upper limit ~{AG_UPPER_REF:.0f}; laboratory-dependent)."]
    used = ag
    if albumin is not None:
        used = corrected_anion_gap(ag, albumin)
        calc["albumin_corrected_anion_gap"] = round(used, 1)
        expl.append(f"Albumin-corrected AG = AG + 2.5 x (4.0 - albumin) = {used:.1f} mmol/L (albumin {albumin:.1f} g/dL).")
    else:
        findings.append(Finding(code="AG_ALBUMIN_MISSING", title="Albumin not provided: AG not albumin-corrected",
                                detail="Hypoalbuminemia lowers the AG and can mask a true high-AG acidosis. Interpret the "
                                       "uncorrected AG cautiously.", certainty=C.CONFIRMED))
    if ag < AG_LOW_SUSPICIOUS:
        findings.append(Finding(code="AG_VERY_LOW", title="Unusually low anion gap",
                                detail="Consider lab error, hypoalbuminemia, paraproteinemia, bromide/lithium, or severe "
                                       "hypercalcemia/hypermagnesemia.", certainty=C.POSSIBLE, severity=P.WARNING))
    if used > AG_UPPER_REF:
        sev = P.WARNING if used >= AG_HIGH_WARNING else P.INFO
        extra = " AG >= 20 usually indicates a metabolic acidosis irrespective of pH [2]." if used >= AG_HIGH_WARNING else ""
        findings.append(Finding(code="AG_ELEVATED", title=f"Elevated {'albumin-corrected ' if albumin is not None else ''}anion gap",
                                detail=f"AG {used:.1f} mmol/L exceeds ~{AG_UPPER_REF:.0f}: high-anion-gap metabolic acidosis pattern "
                                       f"(lactate, ketones, renal failure, toxins)." + extra,
                                certainty=C.CONFIRMED if used >= AG_HIGH_WARNING else C.POSSIBLE, severity=sev))
        dr = delta_ratio(used, hco3)
        if dr is not None:
            calc["delta_ratio"] = round(dr, 2)
            expl.append(f"Delta ratio = (AG - 12) / (24 - HCO3) = {dr:.2f}.")
            cav = (" Delta ratio is an approximation assuming baseline AG 12 and HCO3 24; it is unreliable with chronic "
                   "respiratory disorders, mixed ketoacidosis/lactic states, and variable baselines [7].")
            if dr < 0.4:
                findings.append(Finding(code="MIXED_HAGMA_NAGMA_POSSIBLE", title="Delta ratio < 0.4: hyperchloremic (non-gap) component",
                                        detail=f"Ratio {dr:.2f}: HCO3 fall exceeds AG rise; suggests predominant non-gap acidosis."
                                               + cav, certainty=C.POSSIBLE, severity=P.WARNING))
            elif dr < 0.8:
                findings.append(Finding(code="MIXED_HAGMA_NAGMA_POSSIBLE", title="Delta ratio 0.4-0.8: combined high-gap and non-gap acidosis possible",
                                        detail=f"Ratio {dr:.2f}." + cav, certainty=C.POSSIBLE, severity=P.WARNING))
            elif dr <= 2.0:
                findings.append(Finding(code="DELTA_RATIO_TYPICAL_HAGMA", title="Delta ratio 0.8-2.0: typical of high-anion-gap acidosis",
                                        detail=f"Ratio {dr:.2f}." + cav, certainty=C.POSSIBLE))
            else:
                findings.append(Finding(code="MIXED_HAGMA_MALK_POSSIBLE", title="Delta ratio > 2: concurrent metabolic alkalosis or high baseline HCO3 possible",
                                        detail=f"Ratio {dr:.2f}." + cav, certainty=C.POSSIBLE, severity=P.WARNING))
        else:
            findings.append(Finding(code="MIXED_HAGMA_MALK_POSSIBLE", title="High anion gap with HCO3 >= 24: possible concurrent metabolic alkalosis",
                                    detail="The AG is elevated but HCO3 has not fallen, so the delta ratio is undefined. This "
                                           "pattern raises the possibility of a high-gap acidosis masked by a metabolic alkalosis, "
                                           "or a high baseline HCO3 (e.g. chronic CO2 retention).",
                                    certainty=C.POSSIBLE, severity=P.WARNING))
    elif hco3 < HCO3_LOW:
        findings.append(Finding(code="NAGMA_PATTERN", title="Low HCO3 with normal anion gap: non-gap (hyperchloremic) acidosis pattern",
                                detail="Consider GI bicarbonate loss, renal tubular acidosis, or chloride-rich fluid load. "
                                       "Interpretation depends on a correct AG reference range and albumin.",
                                certainty=C.POSSIBLE))
    return calc, findings, expl


# ------------------------------ oxygenation ------------------------------
def assess_oxygenation(pao2: Optional[float], fio2: Optional[float]):
    """Returns (pf_ratio or None, findings, explanation lines)."""
    findings: list[Finding] = []
    expl: list[str] = []
    pf = None
    if pao2 is not None:
        if pao2 < SEVERE_HYPOXEMIA_PAO2:
            findings.append(Finding(code="SEVERE_HYPOXEMIA", title="Severe hypoxemia", detail=f"PaO2 {pao2:.0f} mmHg (<40).",
                                    certainty=C.CONFIRMED, severity=P.CRITICAL))
        elif pao2 < HYPOXEMIA_PAO2:
            findings.append(Finding(code="HYPOXEMIA", title="Hypoxemia", detail=f"PaO2 {pao2:.0f} mmHg (<60) at the stated conditions.",
                                    certainty=C.CONFIRMED, severity=P.WARNING))
    if pao2 is not None and fio2 is not None:
        pf = pao2_fio2_ratio(pao2, fio2)
        expl.append(f"PaO2/FiO2 = {pao2:.0f} / {fio2:.2f} = {pf:.0f} mmHg.")
        if pf >= 400:
            band = "within normal range (>=400)"
        elif pf >= 300:
            band = "mildly reduced (300-399)"
        elif pf >= 200:
            band = "moderately reduced (200-299; Berlin 'mild' oxygenation band)"
        elif pf >= 100:
            band = "severely reduced (100-199; Berlin 'moderate' band)"
        else:
            band = "very severely reduced (<100; Berlin 'severe' band)"
        sev = P.INFO if pf >= 300 else (P.WARNING if pf >= 100 else P.CRITICAL)
        findings.append(Finding(code="PF_RATIO", title=f"PaO2/FiO2 {pf:.0f} mmHg: {band}",
                                detail="This is an oxygenation index only. It is NOT a diagnosis of ARDS, which additionally "
                                       "requires timing, imaging, PEEP and exclusion of cardiac failure [8]. FiO2 estimates from "
                                       "low-flow devices are imprecise.", certainty=C.CONFIRMED, severity=sev))
    elif pao2 is not None:
        expl.append("FiO2 not provided: PaO2/FiO2 not calculated (room air is NOT assumed).")
    return pf, findings, expl


# ------------------------------ lactate / electrolytes ------------------------------
def assess_lactate(lactate: float, ph: float, hco3: float) -> list[Finding]:
    f: list[Finding] = []
    if lactate >= LACTATE_MARKED:
        f.append(Finding(code="LACTATE_MARKED", title="Markedly elevated lactate",
                         detail=f"Lactate {lactate:.1f} mmol/L (>=4): significant hypoperfusion/shock or other causes should be "
                                "urgently considered clinically.", certainty=C.CONFIRMED, severity=P.CRITICAL))
    elif lactate > LACTATE_UPPER:
        f.append(Finding(code="LACTATE_ELEVATED", title="Elevated lactate",
                         detail=f"Lactate {lactate:.1f} mmol/L (>2).", certainty=C.CONFIRMED, severity=P.WARNING))
    else:
        f.append(Finding(code="LACTATE_NORMAL", title="Lactate within normal limits", detail=f"Lactate {lactate:.1f} mmol/L.",
                         certainty=C.CONFIRMED))
    if lactate > LACTATE_UPPER and ph < PH_LOW and hco3 < HCO3_LOW:
        f.append(Finding(code="LACTIC_ACIDOSIS_POSSIBLE", title="Lactic acidosis contribution possible",
                         detail="Acidemia with low HCO3 and elevated lactate. Lactate may not account for the entire acidosis; "
                                "other anions (ketones, toxins, uremia) can coexist.", certainty=C.POSSIBLE, severity=P.WARNING))
    return f


def assess_electrolytes(sodium, potassium, chloride, hco3, ag_normal: Optional[bool]) -> list[Finding]:
    f: list[Finding] = []
    if potassium is not None:
        if potassium < K_CRITICAL[0] or potassium > K_CRITICAL[1]:
            f.append(Finding(code="POTASSIUM_CRITICAL", title="Critical potassium", detail=f"K+ {potassium:.1f} mmol/L.",
                             certainty=C.CONFIRMED, severity=P.CRITICAL))
        elif potassium < K_RANGE[0]:
            f.append(Finding(code="HYPOKALEMIA", title="Hypokalemia", detail=f"K+ {potassium:.1f} mmol/L.", certainty=C.CONFIRMED, severity=P.WARNING))
        elif potassium > K_RANGE[1]:
            f.append(Finding(code="HYPERKALEMIA", title="Hyperkalemia", detail=f"K+ {potassium:.1f} mmol/L.", certainty=C.CONFIRMED, severity=P.WARNING))
    if sodium is not None and not (NA_RANGE[0] <= sodium <= NA_RANGE[1]):
        f.append(Finding(code="SODIUM_ABNORMAL", title="Hyponatremia" if sodium < NA_RANGE[0] else "Hypernatremia",
                         detail=f"Na+ {sodium:.0f} mmol/L.", certainty=C.CONFIRMED, severity=P.WARNING))
    if chloride is not None:
        if chloride > CL_RANGE[1]:
            extra = " With low HCO3 and a normal AG this supports a hyperchloremic acidosis." if (hco3 < HCO3_LOW and ag_normal) else ""
            f.append(Finding(code="HYPERCHLOREMIA", title="Hyperchloremia", detail=f"Cl- {chloride:.0f} mmol/L." + extra,
                             certainty=C.CONFIRMED if not extra else C.POSSIBLE))
        elif chloride < CL_RANGE[0]:
            extra = " Hypochloremia commonly accompanies metabolic alkalosis." if hco3 > HCO3_HIGH else ""
            f.append(Finding(code="HYPOCHLOREMIA", title="Hypochloremia", detail=f"Cl- {chloride:.0f} mmol/L." + extra,
                             certainty=C.CONFIRMED))
    return f


def data_consistency_finding(ph: float, paco2: float, hco3: float) -> Optional[Finding]:
    from .validation import hh_discrepancy
    if is_hh_consistent(ph, hco3, paco2):
        return None
    d = hh_discrepancy(ph, hco3, paco2)
    return Finding(code="HH_INCONSISTENT", title="pH, PaCO2 and HCO3 are internally inconsistent",
                   detail=f"Measured pH differs from the Henderson-Hasselbalch value by {d:+.2f}. Possible transcription error, "
                          "mixed arterial/venous values, non-simultaneous samples, or a calculated vs measured HCO3 mismatch. "
                          "All interpretation below is unreliable until verified.", certainty=C.CONFIRMED, severity=P.CRITICAL)
