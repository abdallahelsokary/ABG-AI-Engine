from fastapi.testclient import TestClient

from abg_ai import HybridEngine
from api.main import create_app

client = TestClient(create_app(HybridEngine()))  # no ML model
GOOD = {"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100}


def test_health():
    j = client.get("/health").json()
    assert j["status"] == "ok" and j["version"] == "0.2.0" and j["ml_available"] is False


def test_model_info_without_model():
    j = client.get("/model-info").json()
    assert j["ml_available"] is False and "dataset" in j["note"]


def test_analyze_rule_based_only():
    r = client.post("/analyze", json=GOOD)
    assert r.status_code == 200
    j = r.json()
    assert j["rule_based"]["classification"] == "metabolic_acidosis"
    assert j["ml_available"] is False and j["agreement"] == "ml_unavailable"
    assert j["requires_clinician_review"] is True and j["disclaimer"]


def test_predict_503_without_model():
    r = client.post("/predict", json=GOOD)
    assert r.status_code == 503 and r.json()["error"] == "ml_unavailable"


def test_validation_error_is_structured_and_does_not_echo_values():
    r = client.post("/analyze", json={"ph": 3.0, "paco2": 40, "hco3": 24})
    assert r.status_code == 422
    j = r.json()
    assert j["error"] == "validation_error" and j["details"][0]["field"] == "ph"
    assert "3.0" not in r.text.replace("6.5", "")  # submitted value not echoed back


def test_unknown_and_missing_fields_rejected():
    assert client.post("/analyze", json={"ph": 7.4, "paco2": 40}).status_code == 422
    assert client.post("/analyze", json={**GOOD, "name": "x"}).status_code == 422


def test_docs_available():
    assert client.get("/docs").status_code == 200 and client.get("/openapi.json").status_code == 200
