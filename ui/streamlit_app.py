"""Streamlit interface for the ABG AI Engine.  Run:  streamlit run ui/streamlit_app.py

Research/educational prototype. Nothing entered here is stored or logged by this app.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from abg_ai import __version__  # noqa: E402
from abg_ai.hybrid_engine import HybridEngine  # noqa: E402
from abg_ai.plots import acid_base_figure  # noqa: E402
from abg_ai.schemas import DISCLAIMER  # noqa: E402
from abg_ai.validation import LIMITS  # noqa: E402

st.set_page_config(page_title="ABG AI Engine", page_icon="🩸", layout="wide")


@st.cache_resource
def get_engine() -> HybridEngine:
    return HybridEngine.from_model_dir()


st.title("🩸 ABG AI Engine")
st.caption(f"v{__version__} · Abdallah Elsokary · hybrid rule-based + optional ML")
st.error("⚠️ " + DISCLAIMER)

OPTIONAL = [("pao2", "PaO2 (mmHg)", 90.0), ("fio2", "FiO2 (fraction, e.g. 0.4)", 0.21), ("sodium", "Sodium (mmol/L)", 140.0),
            ("potassium", "Potassium (mmol/L)", 4.0), ("chloride", "Chloride (mmol/L)", 104.0),
            ("albumin", "Albumin (g/dL)", 4.0), ("lactate", "Lactate (mmol/L)", 1.0)]

with st.sidebar:
    st.header("Arterial blood gas")
    values = {
        "ph": st.number_input("pH", value=7.40, step=0.01, format="%.2f"),
        "paco2": st.number_input("PaCO2 (mmHg)", value=40.0, step=1.0),
        "hco3": st.number_input("HCO3 (mmol/L)", value=24.0, step=1.0),
    }
    st.subheader("Optional values")
    for key, label, default in OPTIONAL:
        if st.checkbox(f"Provide {label.split(' (')[0]}", key=f"use_{key}"):
            values[key] = st.number_input(label, value=default, step=0.01 if key == "fio2" else 1.0, key=f"val_{key}")
    st.caption("Assumes an ARTERIAL sample at 37 °C, adult, sea level.")

try:
    result = get_engine().analyze(values)
except ValidationError as exc:
    st.warning("Input rejected as physiologically implausible:")
    for e in exc.errors():
        st.write(f"- **{e['loc'][0]}**: {e['msg']}")
    st.stop()

rule = result.rule_based
c1, c2, c3 = st.columns(3)
c1.metric("Rule-based classification", rule.classification.value.replace("_", " "))
c2.metric("pH status", rule.ph_status)
c3.metric("Possible mixed disorder", "yes" if rule.possible_mixed_disorder else "no")
st.write(rule.summary)

for w in result.warnings:
    {"critical": st.error, "warning": st.warning, "info": st.info}[w.severity.value](f"{w.severity.value.upper()}: {w.message}")

left, right = st.columns([1, 1])
with left:
    st.subheader("Calculations")
    st.table({k.replace("_", " "): ("-" if v is None else v) for k, v in rule.calculations.items()})
    if result.missing_parameters:
        st.caption("Not provided: " + ", ".join(result.missing_parameters))
    st.subheader("Machine-learning engine")
    st.write(result.ml_status)
    if result.ml_prediction:
        st.write(f"Prediction: **{result.ml_prediction.predicted_label}** · agreement: **{result.agreement}**")
        st.caption(result.ml_prediction.score_note)
        st.bar_chart(result.ml_prediction.model_scores)
with right:
    st.subheader("Acid-base map")
    st.pyplot(acid_base_figure((values["paco2"], values["hco3"]), "This sample"))

st.subheader("Findings")
for f in rule.findings:
    with st.expander(f"[{f.certainty.value} · {f.severity.value}] {f.title}"):
        st.write(f.detail)

with st.expander("Step-by-step reasoning"):
    for line in result.explanation:
        st.write("- " + line)
