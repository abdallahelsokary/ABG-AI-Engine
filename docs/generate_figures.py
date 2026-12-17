"""Regenerate README figures from the engine's own constants.

Illustrative only: every curve is a formula from abg_ai/clinical_rules.py; the example point is the
README demo values, not a patient. Requires matplotlib (pip install matplotlib).
Run from the project root:  python docs/generate_figures.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from abg_ai import analyze  # noqa: E402
from abg_ai import clinical_rules as cr  # noqa: E402

OUT = ROOT / "docs" / "img"
OUT.mkdir(parents=True, exist_ok=True)
EX = {"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100, "albumin": 4.0, "lactate": 6.0,
      "pao2": 90, "fio2": 0.4}
res = analyze(EX)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def acid_base_map():
    from abg_ai.plots import acid_base_figure
    fig = acid_base_figure((EX["paco2"], EX["hco3"]), "README example (pH 7.20)")
    ax = fig.axes[0]
    ax.annotate(res.classification.value.replace("_", " "), (EX["paco2"], EX["hco3"]), xytext=(14, -22),
                textcoords="offset points", fontsize=9, arrowprops=dict(arrowstyle="-", color="black"))
    fig.savefig(OUT / "acid_base_map.png", dpi=150, bbox_inches="tight")


def delta_ratio():
    fig, ax = plt.subplots(figsize=(8, 5.5))
    d = np.linspace(0, 24, 100)
    ax.fill_between(d, 0, 0.4 * d, color="#1f77b4", alpha=0.3, label="< 0.4  non-gap acidosis")
    ax.fill_between(d, 0.4 * d, 0.8 * d, color="#17becf", alpha=0.3, label="0.4-0.8  gap + non-gap")
    ax.fill_between(d, 0.8 * d, 2.0 * d, color="#d62728", alpha=0.3, label="0.8-2.0  typical high-gap")
    ax.fill_between(d, 2.0 * d, 40, color="#9467bd", alpha=0.3, label="> 2  possible concurrent metabolic alkalosis")
    ag = res.calculations["albumin_corrected_anion_gap"]
    ax.scatter([cr.HCO3_REF - EX["hco3"]], [ag - cr.AG_UPPER_REF], s=110, c="black", marker="*", zorder=5,
               label=f"README example (ratio {res.calculations['delta_ratio']})")
    ax.set(xlim=(0, 24), ylim=(0, 40), xlabel="Delta HCO3 = 24 - HCO3 (mmol/L)",
           ylabel="Delta AG = AG - 12 (mmol/L)", title="Delta ratio zones (possible interpretations, not diagnoses)")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "delta_ratio.png", dpi=150); plt.close(fig)


def oxygenation():
    fig, ax = plt.subplots(figsize=(9, 2.6))
    bands = [(0, 100, "#7f0000", "<100"), (100, 200, "#d62728", "100-199"), (200, 300, "#ff7f0e", "200-299"),
             (300, 400, "#f2c94c", "300-399"), (400, 600, "#2ca02c", ">=400")]
    for lo, hi, col, lab in bands:
        ax.barh(0, hi - lo, left=lo, color=col, edgecolor="white", height=0.5)
        ax.text((lo + hi) / 2, 0, lab, ha="center", va="center", fontsize=9, color="white" if col != "#f2c94c" else "black")
    pf = res.calculations["pao2_fio2_ratio"]
    ax.plot([pf], [0.38], marker="v", color="black", ms=10)
    ax.text(pf, 0.5, f"example: {pf:.0f}", ha="center", fontsize=9)
    ax.set(xlim=(0, 600), ylim=(-0.4, 0.8), xlabel="PaO2/FiO2 (mmHg)", yticks=[],
           title="Oxygenation index bands (index only - not an ARDS diagnosis)")
    ax.spines["left"].set_visible(False)
    fig.tight_layout(); fig.savefig(OUT / "oxygenation_bands.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    acid_base_map(); delta_ratio(); oxygenation()
    print("figures written to", OUT)
