# Contributing

1. Fork, create a branch, `pip install -e ".[ml,api,dev,ui]"`, run `python -m pytest -q`.
2. Clinical changes (formulas, thresholds, wording of findings) must cite a primary source and update `docs/CLINICAL_LOGIC.md` and tests.
3. **Never** commit patient data, real clinical datasets, credentials, or trained models. Use made-up values in issues and tests.
4. Keep the rule engine free of ML dependencies (`abg_ai/` must import only pydantic and the standard library, except `plots.py`).
