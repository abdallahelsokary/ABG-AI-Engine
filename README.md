# 🩸 ABG AI Engine

![tests](https://github.com/YOUR-USERNAME/ABG-AI-Engine/actions/workflows/tests.yml/badge.svg) ![version](https://img.shields.io/badge/version-0.2.0-blue) ![python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white) ![license](https://img.shields.io/badge/license-MIT-green) ![status](https://img.shields.io/badge/status-research%20prototype-orange) ![not a medical device](https://img.shields.io/badge/NOT%20a%20medical%20device-red)

**Developer:** Abdallah Elsokary · **Version:** 0.2.0 · **License:** MIT
**Type:** Hybrid clinical decision-support *research prototype* for arterial blood gas (ABG) interpretation, combining a transparent rule-based engine with an optional machine-learning model.

> ⚠️ **Not a medical device.** For research and education only. Not clinically validated or approved by any regulator. Results require
> interpretation by a qualified clinician in the context of the whole patient. ML outputs are not diagnoses. Clinical deployment would
> require external validation and regulatory approval.

## Contents
[Overview](#overview) · [Architecture](#architecture) · [How the rules decide](#how-the-rules-decide) · [Visual guide](#visual-guide) · [Features](#features) · [Installation](#installation) · [Usage](#usage) · [Web UI](#web-interface) · [API](#api) · [Docker](#docker) · [ML training](#ml-training) · [Testing](#testing) · [Limitations](#limitations) · [Roadmap](#roadmap) · [License](#license)

## Overview
| Component | Module | Needs |
|---|---|---|
| Rule-based clinical engine | `abg_ai/engine.py`, `clinical_rules.py` | `pydantic` only |
| ML engine (Random Forest) | `training/` | pandas, NumPy, scikit-learn, joblib **+ a real adjudicated dataset** |
| Hybrid decision logic | `abg_ai/hybrid_engine.py` | rules (+ ML if available) |
| REST API | `api/main.py` | FastAPI, uvicorn |

The rule engine always runs. With no trained model, everything works rule-based and reports that ML training needs a legitimate dataset.
**No trained model and no dataset are shipped.**

## Architecture
```mermaid
flowchart LR
    IN[/"ABG input<br/>pH, PaCO2, HCO3 + optional values"/] --> V["Validation<br/>(pydantic, physiological limits)"]
    V --> R["Rule-based engine<br/>always runs"]
    V -. optional .-> M["ML predictor<br/>Random Forest"]
    R --> H{{"Hybrid engine"}}
    M --> H
    H --> OUT["Result<br/>rule interpretation (primary)<br/>ML class + scores (adjunct)<br/>agreement - warnings - missing data - explanation"]
    API["FastAPI<br/>/analyze /predict /health /model-info"] --> V
    style R fill:#d4edda,stroke:#2ca02c
    style M fill:#fff3cd,stroke:#e0a800
    style H fill:#cfe2ff,stroke:#0d6efd
```

### Hybrid safety logic
ML is an *adjunct*. It can add checks but can never remove or soften a rule-based warning.
```mermaid
flowchart TD
    A[Rule result] --> B{ML model available?}
    B -- no --> C[Rules only + note that ML needs a dataset]
    B -- yes --> D[ML prediction + model scores]
    D --> E{Same class as rules?}
    E -- yes --> F[agreement = agree]
    E -- no --> G[agreement = disagree<br/>WARNING, rules stay primary]
    D --> H{ML says normal but rules found<br/>an abnormality or critical warning?}
    H -- yes --> I[CRITICAL consistency warning]
    D --> J{Low score or many imputed features<br/>or inconsistent inputs?}
    J -- yes --> K[Reliability warnings]
    F --> L[Final output: clinician review always required]
    G --> L
    I --> L
    K --> L
    C --> L
```

## How the rules decide
```mermaid
flowchart TD
    S[pH] --> P{pH}
    P -- "&lt; 7.35 acidemia" --> A{HCO3 &lt; 22 ?<br/>PaCO2 &gt; 45 ?}
    P -- "&gt; 7.45 alkalemia" --> K{HCO3 &gt; 26 ?<br/>PaCO2 &lt; 35 ?}
    P -- "7.35 - 7.45" --> N{Any value abnormal?}
    A -- both --> MA[mixed_acidosis]
    A -- "HCO3 only" --> MET[metabolic_acidosis]
    A -- "PaCO2 only" --> RES[respiratory_acidosis]
    A -- neither --> IND[other_or_indeterminate]
    K -- both --> MK[mixed_alkalosis]
    K -- "HCO3 only" --> MALK[metabolic_alkalosis]
    K -- "PaCO2 only" --> RALK[respiratory_alkalosis]
    K -- neither --> IND
    N -- no --> NORM[normal]
    N -- yes --> IND2["other_or_indeterminate<br/>(compensated or mixed - cannot be<br/>separated from one ABG)"]
    MET --> C1["Winter's formula<br/>concurrent respiratory disorder?"]
    MALK --> C2["Expected PaCO2<br/>concurrent respiratory disorder?"]
    RES --> C3["Acute vs chronic HCO3<br/>concurrent metabolic disorder?"]
    RALK --> C3
    C1 --> AG["Anion gap - albumin correction<br/>delta ratio - lactate"]
```

## Visual guide
All figures below are generated from the engine's own constants (`python docs/generate_figures.py`), so they stay in sync with the code.
The black star is the README demo case (pH 7.20, PaCO2 25, HCO3 10, Na 140, Cl 100, albumin 4.0, lactate 6.0, PaO2 90 on FiO2 0.4), not a patient.

### Acid-base map
pH isopleths (Henderson-Hasselbalch) with the reference box and the expected-compensation bands the engine uses. A point outside its
band is flagged as a **possible** concurrent disorder.

![Acid-base map](docs/img/acid_base_map.png)

### Delta ratio zones
Where an anion-gap acidosis falls between "non-gap", "mixed gap + non-gap", "typical high-gap" and "possible concurrent metabolic alkalosis".
Zone boundaries are 0.4, 0.8 and 2.0 and are approximations, not diagnoses.

![Delta ratio zones](docs/img/delta_ratio.png)

### Oxygenation index
PaO2/FiO2 bands used for the oxygenation finding (an index only, not an ARDS diagnosis).

![Oxygenation bands](docs/img/oxygenation_bands.png)

### ML training pipeline
```mermaid
flowchart LR
    D[("Clinician-adjudicated<br/>CSV (you provide)")] --> V["Dataset validation<br/>labels, missing, ranges,<br/>class distribution"]
    V --> S["Patient-grouped split<br/>StratifiedGroupKFold<br/>no patient overlap"]
    S --> T["Median imputation +<br/>Random Forest"]
    T --> E["Held-out evaluation<br/>accuracy, balanced accuracy,<br/>report, confusion matrix"]
    T --> J[("Joblib model +<br/>metadata + SHA-256")]
    J --> P["training/predict.py<br/>model scores (NOT calibrated)"]
    style D fill:#fff3cd,stroke:#e0a800
```

## Features
- pH classification; metabolic/respiratory primary disorders; mixed acidosis/alkalosis by threshold.
- Winter's formula, expected PaCO2 in metabolic alkalosis, acute vs chronic respiratory patterns (with stated limits).
- Anion gap, albumin-corrected AG, delta ratio; possible mixed-disorder detection (high-gap + non-gap, high-gap + metabolic alkalosis, and more).
- PaO2/FiO2, hypoxemia, lactate and electrolyte integration; Henderson-Hasselbalch internal-consistency check.
- Every finding is labelled **confirmed** (deterministic from the numbers) or **possible** (depends on assumptions or context).
- ML never overrides a rule-based warning; disagreements are reported. Model scores are **not** calibrated probabilities.
- Patient-grouped train/test split, dataset validation, accuracy / balanced accuracy / classification report / confusion matrix.

## Installation
**Windows (PowerShell)**
```powershell
cd ABG-AI-Engine-v0.2
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process Bypass
python -m pip install --upgrade pip
pip install -r requirements.txt
```
**macOS / Linux**
```bash
cd ABG-AI-Engine-v0.2
python3 -m venv .venv && source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Minimal rule-engine-only install: `pip install pydantic`. Extras: `pip install -e ".[ml,api,dev,ui]"`. To regenerate the figures: `pip install -e ".[docs]"`.

## Usage
```python
from abg_ai import analyze, HybridEngine
r = analyze({"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100, "albumin": 4.0, "lactate": 6.0})
print(r.classification.value, r.calculations, r.possible_mixed_disorder)

result = HybridEngine.from_model_dir().analyze({"ph": 7.2, "paco2": 25, "hco3": 10})  # ML optional
```
Run `python examples/rule_based_example.py`. Abridged output for the demo case (no ML model present):
```json
{
  "classification": "metabolic_acidosis",
  "ph_status": "acidemia",
  "calculations": {
    "henderson_hasselbalch_ph": 7.21,
    "winters_expected_paco2_low": 21.0,
    "winters_expected_paco2_high": 25.0,
    "anion_gap": 30.0,
    "albumin_corrected_anion_gap": 30.0,
    "delta_ratio": 1.29,
    "pao2_fio2_ratio": 225.0
  },
  "possible_mixed_disorder": false,
  "warnings": [
    "warning: Elevated albumin-corrected anion gap",
    "warning: PaO2/FiO2 225 mmHg: moderately reduced (200-299; Berlin 'mild' oxygenation band)",
    "critical: Markedly elevated lactate",
    "warning: Lactic acidosis contribution possible"
  ],
  "missing_parameters": [
    "potassium"
  ],
  "ml_available": false,
  "agreement": "ml_unavailable"
}
```
Each finding also carries `certainty` (confirmed/possible), `severity` (info/warning/critical), and the full result includes a step-by-step `explanation`.

## Web interface
```bash
pip install -e ".[ui]"
streamlit run ui/streamlit_app.py      # opens http://localhost:8501
```
Enter an ABG in the sidebar to see the classification, warnings, calculations, findings, step-by-step reasoning and the acid-base map with your sample plotted.
Nothing entered is stored by the app.

## API
```bash
uvicorn api.main:app --reload        # Swagger UI: http://127.0.0.1:8000/docs
```
| Endpoint | Purpose |
|---|---|
| `POST /analyze` | Hybrid analysis (rules always; ML if a model exists) |
| `POST /predict` | ML-only; `503 ml_unavailable` when no model |
| `GET /health` | Status, version, ML availability |
| `GET /model-info` | Model metadata, or the reason it is unavailable |

Inputs: `ph, paco2, hco3` required; `pao2, fio2 (fraction), sodium, potassium, chloride, albumin (g/dL), lactate` optional. Unknown fields are
rejected. Request bodies are never logged and validation errors do not echo submitted values. See `examples/api_example.py`.

## Docker
```bash
docker build -t abg-ai-engine .
docker run -p 8000:8000 abg-ai-engine                                   # rule-based only
docker run -p 8000:8000 -v "$PWD/artifacts:/app/artifacts" abg-ai-engine  # with your trained model
```
Then open http://localhost:8000/docs.

## ML training
```bash
python -m training.train --data data/my_adjudicated.csv --out artifacts
python -m training.predict --json '{"ph":7.3,"paco2":30,"hco3":14}'
```
Dataset requirements and format: `data/README.md`, `docs/DATA_DICTIONARY.md`. Set `ABG_MODEL_DIR` to load models from another folder.
Without a valid dataset the trainer exits with a clear message and trains nothing. After training, `artifacts/abg_evaluation_report.txt`
contains the classification report and confusion matrix (internal results only; they do not establish clinical validity).

## Testing
```bash
python -m pytest -q
```
59 tests cover each disorder, compensation, mixed-disorder warnings, formulas, invalid inputs, missing values, ML-unavailable fallback, the API and the web UI.
GitHub Actions (`.github/workflows/tests.yml`) runs them on Ubuntu and Windows with Python 3.10-3.12, runs the rule engine with minimal dependencies, and blocks any committed dataset or model file.
Training-pipeline tests use random-noise tables generated in a temp folder purely to exercise code paths; they say nothing about clinical performance.

## Limitations
Single-sample, adult, sea-level, arterial, 37 °C assumptions; compensation formulas are population approximations; acuity cannot be
established from one ABG; delta ratio and AG depend on lab-specific ranges; no paediatric, pregnancy or altitude adjustments; no trends or
history; the ML component is unvalidated until trained and externally validated. Details: `docs/CLINICAL_LOGIC.md`, `docs/MODEL_CARD.md`.
Literature references in the code must be verified against primary sources before publication.

## Roadmap
- [x] Rule engine, hybrid logic, API, grouped-split ML pipeline
- [ ] Externally validated ML model
- [ ] Probability calibration with reliability analysis
- [ ] Venous gas support, kPa and g/L unit conversion
- [ ] Paediatric ranges, trend analysis
- [x] CI pipeline, Docker image, Streamlit UI

## License
MIT © 2026 Abdallah Elsokary
