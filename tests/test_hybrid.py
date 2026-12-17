from abg_ai import HybridEngine
from abg_ai.schemas import MLPrediction


class FakePredictor:
    """Test double: NOT a trained model and carries no clinical meaning."""

    def __init__(self, label, score=0.9, imputed=()):
        self.label, self.score, self.imputed = label, score, list(imputed)

    def predict(self, sample):
        return MLPrediction(predicted_label=self.label, model_scores={self.label: self.score}, top_score=self.score,
                            scores_are_calibrated_probabilities=False, score_note="test", imputed_features=self.imputed)

    def info(self):
        return {}


ACIDOSIS = {"ph": 7.20, "paco2": 25, "hco3": 10}


def test_ml_unavailable_runs_rules_only():
    r = HybridEngine().analyze(ACIDOSIS)
    assert not r.ml_available and r.agreement == "ml_unavailable" and r.ml_prediction is None
    assert r.rule_based.classification.value == "metabolic_acidosis" and r.requires_clinician_review


def test_load_without_artifacts_degrades_gracefully(tmp_path):
    e = HybridEngine.from_model_dir(tmp_path)
    assert not e.ml_available and "rule-based" in e.ml_status.lower()
    assert e.analyze(ACIDOSIS).rule_based.classification.value == "metabolic_acidosis"


def test_agreement():
    r = HybridEngine(FakePredictor("metabolic_acidosis")).analyze(ACIDOSIS)
    assert r.agreement == "agree" and r.ml_available
    assert r.ml_prediction.scores_are_calibrated_probabilities is False


def test_disagreement_is_reported_and_rules_stay_primary():
    r = HybridEngine(FakePredictor("respiratory_acidosis")).analyze(ACIDOSIS)
    assert r.agreement == "disagree"
    assert any(c.code == "ML_RULE_DISAGREEMENT" for c in r.consistency_checks)
    assert r.rule_based.classification.value == "metabolic_acidosis"


def test_ml_normal_never_overrides_critical_warning():
    r = HybridEngine(FakePredictor("normal")).analyze({"ph": 7.05, "paco2": 25, "hco3": 7})
    chk = [c for c in r.consistency_checks if c.code == "ML_NORMAL_CONTRADICTS_RULES"]
    assert chk and chk[0].severity.value == "critical"
    assert any(w.code == "PH_CRITICAL" for w in r.warnings)  # rule warning retained


def test_low_score_and_imputation_checks():
    r = HybridEngine(FakePredictor("metabolic_acidosis", 0.3, ["pao2", "fio2", "lactate"])).analyze(ACIDOSIS)
    codes = {c.code for c in r.consistency_checks}
    assert {"ML_LOW_SCORE", "ML_MANY_IMPUTED"} <= codes


def test_predictor_exception_falls_back():
    class Boom(FakePredictor):
        def predict(self, sample):
            raise RuntimeError("x")

    r = HybridEngine(Boom("normal")).analyze(ACIDOSIS)
    assert not r.ml_available and any(c.code == "ML_FAILED" for c in r.consistency_checks)
