# Architecture

```
abg_ai/        validation.py (limits, H-H check)  schemas.py (pydantic I/O)  clinical_rules.py (formulas, thresholds)
               engine.py (rule orchestration)     hybrid_engine.py (combiner)
training/      dataset.py (CSV validation)  train.py  evaluate.py  predict.py
api/main.py    FastAPI app factory
```
**Independence.** The rule engine imports nothing from `training/`. `hybrid_engine.load_predictor` imports the ML module lazily and
swallows import/file errors, so a missing scikit-learn or model degrades to rule-only mode.

**Principles.** (1) Rules are primary; ML is an adjunct. (2) ML can add checks, never remove warnings. (3) Every disagreement is
surfaced. (4) Findings carry `certainty` (confirmed/possible) and `severity`. (5) No payload logging. (6) Reject physiologically
implausible input instead of guessing units.

**Hybrid checks:** disagreement; ML "normal" vs abnormal/critical rule output; low top score; many imputed features; inconsistent
inputs; ML runtime failure (falls back to rules).

**Model scores.** Random-forest vote fractions are exposed as `model_scores` with `scores_are_calibrated_probabilities=false`.
`evaluate.py` reports a descriptive top-label ECE only to show how uncalibrated they may be.

**Artifact integrity.** Metadata stores the model SHA-256; loader refuses mismatches. Pickle loading still requires trusted sources.
