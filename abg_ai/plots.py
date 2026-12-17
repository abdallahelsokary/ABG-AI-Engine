"""Optional plotting helpers (requires matplotlib). Curves come from clinical_rules constants."""

from __future__ import annotations

from typing import Optional


def acid_base_figure(point: Optional[tuple[float, float]] = None, point_label: str = "Sample", title: Optional[str] = None):
    """Acid-base map: pH isopleths, reference box and expected-compensation bands.

    point = (PaCO2, HCO3) of the sample to mark. Returns a matplotlib Figure.
    """
    import numpy as np
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    from . import clinical_rules as cr

    fig = Figure(figsize=(9.5, 7))
    ax = fig.subplots()
    x = np.linspace(10, 110, 300)
    for ph in np.arange(6.9, 7.85, 0.1):
        k = 0.0307 * 10 ** (ph - 6.1)
        ax.plot(x, k * x, color="#999", lw=0.8, ls="--")
        if k * 108 <= 50:
            ax.text(108, k * 108 + 0.4, f"pH {ph:.1f}", fontsize=8, color="#555", ha="right", va="bottom")
        else:
            ax.text(49.5 / k, 49.8, f"pH {ph:.1f}", fontsize=8, color="#555", ha="right", va="top")
    ax.add_patch(Rectangle(
        (cr.PACO2_LOW, cr.HCO3_LOW), cr.PACO2_HIGH - cr.PACO2_LOW, cr.HCO3_HIGH - cr.HCO3_LOW,
        fc="#2ca02c", alpha=0.35, ec="#2ca02c", label="Reference (PaCO2 35-45, HCO3 22-26)"))
    h = np.linspace(4, 22, 50)
    lo, hi = zip(*[cr.expected_paco2_winters(v) for v in h])
    ax.fill_betweenx(h, lo, hi, color="#d62728", alpha=0.35, label="Metabolic acidosis: Winter's band")
    h = np.linspace(26, 50, 50)
    lo, hi = zip(*[cr.expected_paco2_metabolic_alkalosis(v) for v in h])
    ax.fill_betweenx(h, lo, hi, color="#9467bd", alpha=0.35, label="Metabolic alkalosis: expected PaCO2")
    p = np.linspace(46, 110, 50)
    a, c = zip(*[cr.expected_hco3_respiratory(v, True) for v in p])
    ax.fill_between(p, a, c, color="#ff7f0e", alpha=0.35, label="Resp. acidosis: acute (lower) to chronic (upper)")
    p = np.linspace(10, 34, 50)
    a, c = zip(*[cr.expected_hco3_respiratory(v, False) for v in p])
    ax.fill_between(p, c, a, color="#1f77b4", alpha=0.35, label="Resp. alkalosis: chronic (lower) to acute (upper)")
    if point is not None:
        ax.scatter([point[0]], [point[1]], s=110, c="black", marker="*", zorder=5, label=point_label)
    ax.set(xlim=(10, 110), ylim=(2, 50), xlabel="PaCO2 (mmHg)", ylabel="HCO3 (mmol/L)",
           title=title or "Acid-base map: pH isopleths and expected compensation bands")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=8, frameon=False)
    return fig
