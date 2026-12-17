# Training data

**This repository ships NO patient data and NO synthetic clinical dataset.**
`abg_training_template.csv` is a header-only template.

## Requirements for a legitimate dataset
- De-identified, lawfully obtained and authorized for this use (ethics/IRB approval, data-use agreement, local privacy law).
- `label` assigned by qualified clinicians (adjudicated, ideally with documented inter-rater agreement). **Never** use the
  output of this project's rule engine as labels - the model would only learn to imitate the rules.
- `patient_id`: a pseudonymous key (never an MRN, name or date). Used to keep all of a patient's rows on one side of the split.
- Units: pH; PaCO2/PaO2 mmHg; HCO3/Na/K/Cl/lactate mmol/L; albumin **g/dL**; FiO2 as a **fraction** (0.21-1.00).
- Allowed labels: `normal, metabolic_acidosis, metabolic_alkalosis, respiratory_acidosis, respiratory_alkalosis,
  mixed_acidosis, mixed_alkalosis, other_or_indeterminate`.
- Minimum enforced by the trainer: 200 rows and 50 patients (far too small for real validation; aim for thousands of patients
  and multiple centres). Missing optional features are allowed and median-imputed.
- Place real files in `data/` (git-ignored; only the template is tracked).
