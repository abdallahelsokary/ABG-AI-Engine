# Clinical logic

Adult, arterial, sea-level, 37 °C. **References below were cited from memory of the literature and must be verified against the
primary sources before any publication or clinical use.** Reference ranges are laboratory-dependent.

## 1. Primary classification (`classify_primary`)
Ranges: pH 7.35-7.45; PaCO2 35-45 mmHg; HCO3 22-26 mmol/L [1 Berend 2014].
- **Acidemia (pH < 7.35):** HCO3 < 22 and PaCO2 > 45 → `mixed_acidosis`; HCO3 < 22 → `metabolic_acidosis`; PaCO2 > 45 → `respiratory_acidosis`; else indeterminate.
- **Alkalemia (pH > 7.45):** HCO3 > 26 and PaCO2 < 35 → `mixed_alkalosis`; HCO3 > 26 → `metabolic_alkalosis`; PaCO2 < 35 → `respiratory_alkalosis`; else indeterminate.
- **Normal pH:** all normal → `normal`; any abnormal value → `other_or_indeterminate` (fully compensated or mixed disorder cannot be separated from one ABG). Never labelled "normal".
The pH direction selects the *primary* process; opposite-direction abnormalities are treated as compensation and then checked below.
The 8 labels are a labelling convention for ML; "mixed" here means same-direction metabolic + respiratory abnormality. Opposing mixed disorders are surfaced as findings.

## 2. Compensation / mixed-disorder checks (all certainty = *possible*)
| Disorder | Rule | Source |
|---|---|---|
| Metabolic acidosis | Expected PaCO2 = 1.5 × HCO3 + 8 ± 2 (Winter's). Above → possible concurrent respiratory acidosis; below → possible respiratory alkalosis | [3] |
| Metabolic alkalosis | Expected PaCO2 = 40 + 0.7 × (HCO3 − 24) ± 5 (low specificity) | [4] |
| Respiratory acidosis | Expected HCO3 rises ≈ 1 (acute) or 3.5 (chronic) mmol/L per 10 mmHg PaCO2 above 40 | [5] |
| Respiratory alkalosis | Expected HCO3 falls ≈ 2 (acute) or 4 (chronic) mmol/L per 10 mmHg PaCO2 below 40 | [5] |

Respiratory checks use ±2 mmol/L tolerance (author's choice). HCO3 below the acute expectation or above the chronic expectation flags a
possible concurrent metabolic disorder; between them → "intermediate/acute-on-chronic". When acute and chronic expectations overlap
(small PaCO2 deviation), acuity is reported as indeterminate. **Limitations:** steady state assumed (compensation takes hours-days),
coefficients are population means with wide scatter, acuity needs history and baseline values.

## 3. Anion gap
- AG = Na − (Cl + HCO3), reference upper limit ≈ 12 (lab-dependent) [2].
- Albumin-corrected AG = AG + 2.5 × (4.0 − albumin g/dL) [6].
- AG ≥ 20 usually indicates metabolic acidosis irrespective of pH [2]. Very low AG (< 3) triggers a data/lab-error warning.
- **Delta ratio** = (AG − 12)/(24 − HCO3), computed only if AG > 12 and HCO3 < 24: < 0.4 non-gap; 0.4-0.8 combined gap + non-gap; 0.8-2 typical high-gap; > 2 possible concurrent metabolic alkalosis/high baseline HCO3 [7]. AG high with HCO3 ≥ 24 → possible masked high-gap acidosis with metabolic alkalosis. Approximate; unreliable with chronic respiratory disease and variable baselines.
- Low HCO3 with normal AG → non-gap acidosis *pattern*.

## 4. Oxygenation
PaO2/FiO2 with bands ≥ 400, 300-399, 200-299, 100-199, < 100 (upper bands mirror Berlin definition cut-offs) [8]. This is an **index, not an ARDS diagnosis**. PaO2 < 60 warning, < 40 critical. FiO2 must be a fraction; room air is never assumed when FiO2 is absent.

## 5. Lactate and electrolytes
Lactate > 2 mmol/L elevated, ≥ 4 marked (critical flag) [9]; lactic-acidosis contribution only "possible". K < 3.0 or > 6.0 critical; K 3.5-5.0, Na 135-145, Cl 98-107 reference.

## 6. Data consistency
Henderson-Hasselbalch: pH = 6.1 + log10(HCO3 / (0.0307 × PaCO2)). |measured − calculated| > 0.06 raises a **critical** data-integrity warning.
Critical pH: < 7.20 or > 7.60.

## 7. Confirmed vs possible
*Confirmed*: deterministic from inputs and a threshold (e.g. AG ≥ 20, lactate ≥ 4, H-H mismatch). *Possible*: relies on a compensation formula, acuity or context.
