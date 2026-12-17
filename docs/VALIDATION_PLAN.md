# Validation plan (proposed)

1. **Rule engine verification:** unit tests (done) + blinded comparison against ≥2 clinicians' interpretations on a pre-specified case set; report agreement (kappa) per category, especially mixed/compensated cases.
2. **Reference-source audit:** verify every formula/threshold/citation against primary sources; record versions.
3. **Dataset governance:** ethics approval, data-use agreement, de-identification review, labelling protocol, dual adjudication with arbitration.
4. **ML internal validation:** patient-grouped CV, learning curves, ablation vs rules-only baseline (does ML add value?).
5. **Calibration:** fit and assess calibration on a separate calibration split (reliability diagrams, Brier, ECE) before exposing probabilities.
6. **External & temporal validation:** different site/period/analyzer; subgroup analyses (age, sex, ICU/ward, chronic lung/renal disease).
7. **Safety analysis:** failure-mode review (wrong units, venous samples), disagreement-rate monitoring, human-factors testing.
8. **Regulatory pathway assessment** (e.g. SaMD classification in the intended jurisdiction) before any clinical use.
