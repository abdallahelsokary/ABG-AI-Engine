# Artifacts

Trained models are written here by `python -m training.train` (`abg_rf_model.joblib`, `abg_model_metadata.json`,
`abg_evaluation_report.txt`). They are git-ignored. **No trained model is included** because no legitimate dataset was provided.

Security: joblib files are pickles; load only artifacts you produced or fully trust. The loader verifies a SHA-256 recorded in the
metadata, which detects corruption/accidental mismatch but is not a signature.
