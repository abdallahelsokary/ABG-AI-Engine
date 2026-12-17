# Data dictionary

| Column | Type | Unit | Required | Limits (hard validation) |
|---|---|---|---|---|
| patient_id | string | pseudonymous key | yes | non-blank; never an identifier |
| label | enum | - | yes | normal, metabolic_acidosis, metabolic_alkalosis, respiratory_acidosis, respiratory_alkalosis, mixed_acidosis, mixed_alkalosis, other_or_indeterminate |
| ph | float | pH | yes | 6.5-8.0 |
| paco2 | float | mmHg | yes | 5-200 |
| hco3 | float | mmol/L | yes | 2-60 |
| pao2 | float | mmHg | no | 10-700 |
| fio2 | float | fraction | no | 0.21-1.00 |
| sodium | float | mmol/L | no | 100-180 |
| potassium | float | mmol/L | no | 1-9 |
| chloride | float | mmol/L | no | 60-140 |
| albumin | float | g/dL | no | 0.5-6.0 |
| lactate | float | mmol/L | no | 0-30 |

Labels must come from clinician adjudication using a written protocol (including how mixed disorders and compensated states are
labelled). Do not derive labels from this project's rules. Limits are plausibility bounds, not reference ranges.
