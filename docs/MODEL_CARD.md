# Model card - ABG Random Forest (v0.2)

**Status:** no model is shipped. This card describes the pipeline and requirements.

**Intended use:** research and education; as a secondary "second opinion" displayed *beside* the rule-based interpretation.
**Out of scope:** diagnosis, triage, treatment decisions, autonomous use, paediatrics/neonates, pregnancy, venous or capillary samples,
altitude, ECMO/extreme physiology, any use without clinician review, any regulated clinical deployment.

**Training data requirements:** see `data/README.md` and `DATA_DICTIONARY.md`; de-identified, lawfully authorized, clinician-adjudicated,
multi-patient, multi-site preferred, documented labelling protocol and inter-rater agreement.

**Architecture:** scikit-learn Pipeline = `SimpleImputer(median, add_indicator=True)` → `RandomForestClassifier(300 trees,
class_weight=balanced_subsample)`. Ten input features; eight output classes. Missing values are imputed (a modelling assumption).

**Evaluation methodology:** `StratifiedGroupKFold` by `patient_id` (no patient in both sets, asserted); reports accuracy, balanced
accuracy, per-class precision/recall/F1, confusion matrix, and descriptive top-label ECE. Metrics are *internal* and **do not
establish clinical validity**. Required next: temporal and external-site validation (see `VALIDATION_PLAN.md`).

**Scores:** forest vote fractions, **not calibrated probabilities**; `calibrated=false` in metadata and API output.

**Known limitations:** class imbalance (mixed and indeterminate classes rare); label noise and inter-rater variability; imputation
effects; label definitions are convention-dependent; model may learn rule-like thresholds and add little over the rules; no
uncertainty quantification; pickle-based storage.

**Potential biases:** case-mix and site bias (ICU vs ward), analyzer/lab differences, missing-not-at-random lab ordering (indicators can
encode ordering behaviour), under-representation of children, pregnancy, chronic lung disease, and demographic groups; documented
race/ethnicity-related measurement issues for oximetry-based variables may affect oxygenation-linked data.

**Clinical safety:** rules remain primary; ML cannot suppress warnings; disagreements and low scores are surfaced; every output
states that clinician review is required.
