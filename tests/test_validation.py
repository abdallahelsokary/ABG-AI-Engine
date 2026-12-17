import pytest
from pydantic import ValidationError

from abg_ai import analyze
from abg_ai.schemas import ABGInput
from abg_ai.validation import henderson_hasselbalch_ph, is_hh_consistent


@pytest.mark.parametrize("bad", [
    {"ph": 5.0, "paco2": 40, "hco3": 24},
    {"ph": 8.5, "paco2": 40, "hco3": 24},
    {"ph": 7.4, "paco2": -3, "hco3": 24},
    {"ph": 7.4, "paco2": 400, "hco3": 24},
    {"ph": 7.4, "paco2": 40, "hco3": 0},
    {"ph": 7.4, "paco2": 40, "hco3": 24, "fio2": 40},       # percent instead of fraction
    {"ph": 7.4, "paco2": 40, "hco3": 24, "fio2": 0.1},
    {"ph": 7.4, "paco2": 40, "hco3": 24, "albumin": 40},     # g/L instead of g/dL
    {"ph": 7.4, "paco2": 40, "hco3": 24, "potassium": 40},
    {"ph": float("nan"), "paco2": 40, "hco3": 24},
    {"ph": float("inf"), "paco2": 40, "hco3": 24},
])
def test_invalid_physiological_values_rejected(bad):
    with pytest.raises(ValidationError):
        analyze(bad)


def test_required_fields_and_unknown_fields():
    with pytest.raises(ValidationError):
        ABGInput(ph=7.4, paco2=40)
    with pytest.raises(ValidationError):
        ABGInput(ph=7.4, paco2=40, hco3=24, patient_name="x")  # extra fields (potential PHI) forbidden


def test_henderson_hasselbalch():
    assert henderson_hasselbalch_ph(24, 40) == pytest.approx(7.40, abs=0.01)
    assert is_hh_consistent(7.40, 24, 40) and not is_hh_consistent(7.40, 10, 80)


def test_valid_boundaries_accepted():
    assert ABGInput(ph=6.5, paco2=5, hco3=2, fio2=0.21, albumin=0.5).fio2 == 0.21
