import pytest

from abg_ai import analyze
from abg_ai import clinical_rules as cr
from abg_ai.schemas import Classification as C


def codes(r):
    return {f.code for f in r.findings}


def test_normal():
    r = analyze({"ph": 7.40, "paco2": 40, "hco3": 24})
    assert r.classification == C.NORMAL and not r.possible_mixed_disorder


def test_metabolic_acidosis_with_appropriate_compensation():
    r = analyze({"ph": 7.25, "paco2": 28, "hco3": 12})  # Winter's: 26 +/-2
    assert r.classification == C.METABOLIC_ACIDOSIS
    assert "MAC_COMPENSATION_APPROPRIATE" in codes(r)


def test_metabolic_alkalosis():
    r = analyze({"ph": 7.52, "paco2": 48, "hco3": 38})  # expected 49.8 +/-5
    assert r.classification == C.METABOLIC_ALKALOSIS
    assert "MALK_COMPENSATION_APPROPRIATE" in codes(r)


def test_respiratory_acidosis_acute_and_chronic():
    acute = analyze({"ph": 7.22, "paco2": 70, "hco3": 27})
    assert acute.classification == C.RESPIRATORY_ACIDOSIS and "RESP_ACUTE_PATTERN" in codes(acute)
    chronic = analyze({"ph": 7.36 - 0.02, "paco2": 70, "hco3": 34})
    assert chronic.classification == C.RESPIRATORY_ACIDOSIS and "RESP_CHRONIC_PATTERN" in codes(chronic)


def test_respiratory_alkalosis_acute():
    r = analyze({"ph": 7.60, "paco2": 20, "hco3": 20})  # acute expected 20
    assert r.classification == C.RESPIRATORY_ALKALOSIS and "RESP_ACUTE_PATTERN" in codes(r)


def test_compensated_pattern_normal_ph_is_indeterminate_not_normal():
    r = analyze({"ph": 7.38, "paco2": 28, "hco3": 16})
    assert r.classification == C.OTHER_OR_INDETERMINATE
    assert r.possible_mixed_disorder and "NORMAL_PH_OPPOSING_PROCESSES" in codes(r)


def test_mixed_acidosis_by_thresholds():
    r = analyze({"ph": 7.05, "paco2": 60, "hco3": 16})
    assert r.classification == C.MIXED_ACIDOSIS and r.possible_mixed_disorder


def test_mixed_alkalosis_by_thresholds():
    r = analyze({"ph": 7.62, "paco2": 30, "hco3": 30})
    assert r.classification == C.MIXED_ALKALOSIS


def test_mixed_warning_metabolic_acidosis_plus_respiratory_acidosis_via_winters():
    r = analyze({"ph": 7.10, "paco2": 38, "hco3": 12})  # expected 24-28 -> too high
    assert r.classification == C.METABOLIC_ACIDOSIS
    assert "MIXED_MAC_RAC_POSSIBLE" in codes(r) and r.possible_mixed_disorder


def test_mixed_warning_metabolic_acidosis_plus_respiratory_alkalosis():
    r = analyze({"ph": 7.34, "paco2": 18, "hco3": 14})  # expected 27-31 -> too low
    assert "MIXED_MAC_RAL_POSSIBLE" in codes(r)


def test_mixed_haggma_metabolic_alkalosis_from_high_ag_and_normal_hco3():
    r = analyze({"ph": 7.42, "paco2": 40, "hco3": 26, "sodium": 140, "chloride": 90, "albumin": 4.0})
    assert "MIXED_HAGMA_MALK_POSSIBLE" in codes(r) and r.possible_mixed_disorder


def test_winters_formula():
    lo, hi = cr.expected_paco2_winters(10)
    assert (lo, hi) == (21.0, 25.0)


def test_anion_gap_corrected_gap_and_delta_ratio():
    assert cr.anion_gap(140, 100, 10) == 30
    assert cr.corrected_anion_gap(12, 2.0) == pytest.approx(17.0)
    assert cr.delta_ratio(30, 10) == pytest.approx(18 / 14)
    assert cr.delta_ratio(10, 10) is None and cr.delta_ratio(30, 25) is None
    r = analyze({"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100, "albumin": 2.0})
    assert r.calculations["anion_gap"] == 30.0
    assert r.calculations["albumin_corrected_anion_gap"] == 35.0
    assert r.calculations["delta_ratio"] == pytest.approx(round(23 / 14, 2))


def test_delta_ratio_low_means_mixed_gap_and_nongap():
    r = analyze({"ph": 7.15, "paco2": 22, "hco3": 8, "sodium": 140, "chloride": 112, "albumin": 4.0})  # AG 20, dr 0.5
    assert "MIXED_HAGMA_NAGMA_POSSIBLE" in codes(r)


def test_nagma_pattern():
    r = analyze({"ph": 7.25, "paco2": 28, "hco3": 12, "sodium": 140, "chloride": 118, "albumin": 4.0})
    assert "NAGMA_PATTERN" in codes(r) and "HYPERCHLOREMIA" in codes(r)


def test_pf_ratio():
    assert cr.pao2_fio2_ratio(80, 0.4) == 200
    r = analyze({"ph": 7.40, "paco2": 40, "hco3": 24, "pao2": 80, "fio2": 0.4})
    assert r.calculations["pao2_fio2_ratio"] == 200
    pf = next(f for f in r.findings if f.code == "PF_RATIO")
    assert "NOT a diagnosis of ARDS" in pf.detail and pf.severity.value == "warning"


def test_pao2_without_fio2_does_not_assume_room_air():
    r = analyze({"ph": 7.40, "paco2": 40, "hco3": 24, "pao2": 80})
    assert r.calculations["pao2_fio2_ratio"] is None and "fio2" in r.missing_parameters


def test_missing_optional_values_are_reported_and_safe():
    r = analyze({"ph": 7.40, "paco2": 40, "hco3": 24})
    assert set(r.missing_parameters) == {"pao2", "fio2", "sodium", "potassium", "chloride", "albumin", "lactate"}
    assert r.calculations["anion_gap"] is None


def test_lactate_and_potassium_warnings():
    r = analyze({"ph": 7.15, "paco2": 25, "hco3": 9, "lactate": 8.0, "potassium": 6.5})
    sev = {w.code: w.severity.value for w in r.warnings}
    assert sev["LACTATE_MARKED"] == "critical" and sev["POTASSIUM_CRITICAL"] == "critical"
    assert sev["PH_CRITICAL"] == "critical" and "LACTIC_ACIDOSIS_POSSIBLE" in sev


def test_inconsistent_inputs_flagged():
    r = analyze({"ph": 7.40, "paco2": 80, "hco3": 10})
    assert "HH_INCONSISTENT" in codes(r)
    assert any(w.code == "HH_INCONSISTENT" and w.severity.value == "critical" for w in r.warnings)


def test_confirmed_vs_possible_distinction():
    r = analyze({"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100, "lactate": 6})
    by = {f.code: f.certainty.value for f in r.findings}
    assert by["AG_ELEVATED"] == "confirmed" and by["LACTIC_ACIDOSIS_POSSIBLE"] == "possible"
