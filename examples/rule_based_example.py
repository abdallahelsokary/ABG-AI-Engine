"""Rule-based example (no ML needed). Run: python examples/rule_based_example.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # run without installing
from abg_ai import analyze  # noqa: E402

# Illustrative values chosen to demonstrate the logic; NOT a patient record.
r = analyze({"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100,
             "albumin": 4.0, "lactate": 6.0, "pao2": 90, "fio2": 0.4})
print(r.classification.value, "|", r.summary)
print("Calculations:", r.calculations)
for f in r.findings:
    print(f"  [{f.certainty.value}/{f.severity.value}] {f.title}")
print("Possible mixed disorder:", r.possible_mixed_disorder)
print(r.disclaimer)
