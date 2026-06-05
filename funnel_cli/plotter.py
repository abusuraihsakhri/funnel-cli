"""
plotter.py
Generate a publication-ready funnel plot with:
  - Scatter of studies (effect vs SE, y-axis inverted)
  - Pseudo-confidence interval funnel (90%, 95%, 99%)
  - Pooled effect vertical line
  - Filled/imputed studies from trim-and-fill (hollow markers)
  - Contour-enhanced option
  - Egger's regression line overlay
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional
import numpy as np

from .stats import FunnelResult


BLUE   = "#1d4ed8"
RED    = "#dc2626"
GREY   = "#6b7280"
LGREY  = "#f8fafc"
BLACK  = "#0f172a"
GREEN  = "#15803d"
AMBER  = "#d97706"
FILL_C = "#9333ea"   # purple for imputed studies


def plot_funnel(
    result: FunnelResult,
    output: str | Path = "funnel_plot.png",
    title: Optional[str] = None,
    effect_label: str = "Effect size",
    show_egger_line: bool = True,
    show_fill: bool = True,
    contour_enhanced: bool = False,
    dpi: int = 150,
) -> Path:
    """
    Generate and save a funnel plot.

    Args:
        result:             FunnelResult from analyse_funnel().
        output:             Output path (.png / .svg / .pdf).
        title:              Optional plot title.
        effect_label:       X-axis label (e.g. "log OR", "SMD", "MD").
        show_egger_line:    Overlay Egger's regression line.
        show_fill:          Show trim-and-fill imputed studies.
        contour_enhanced:   Use contour-enhanced shading (significance regions).
        dpi:                Resolution for raster output.

    Returns:
        Path to saved file.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    from scipy import stats as sp_stats

    eff = result.effects
    se  = result.ses
    n   = len(eff)

    fig, ax = plt.subplots(figsize=(8, 6), facecolor="white")
    ax.set_facecolor(LGREY)
    ax.grid(True, color="white", linewidth=0.7, zorder=0)

    # ── Funnel CI regions ─────────────────────────────────────────────────────
    se_max = float(np.max(se)) * 1.2
    se_range = np.linspace(0, se_max, 300)
    pooled   = result.pooled_effect

    if contour_enhanced:
        # Shade significance regions (p < 0.01, 0.05, 0.10)
        z_vals = [(2.576, "#fef3c7", "p < 0.01"),
                  (1.960, "#fde68a", "0.01 ≤ p < 0.05"),
                  (1.645, "#fca5a5", "0.05 ≤ p < 0.10")]
        for z, color, _ in z_vals:
            lo = pooled - z * se_range
            hi = pooled + z * se_range
            ax.fill_betweenx(se_range, lo, hi, color=color, alpha=0.5, zorder=1)
        # White centre (p ≥ 0.10 significance zone)
        lo_in = pooled - 1.645 * se_range
        hi_in = pooled + 1.645 * se_range
        ax.fill_betweenx(se_range, lo_in, hi_in, color="white", alpha=0.7, zorder=2)
    else:
        # Standard pseudo-CI funnel shading
        ci_configs = [
            (2.576, "#dbeafe", "99% CI"),
            (1.960, "#bfdbfe", "95% CI"),
            (1.645, "#93c5fd", "90% CI"),
        ]
        for z, color, _ in ci_configs:
            lo = pooled - z * se_range
            hi = pooled + z * se_range
            ax.fill_betweenx(se_range, lo, hi, color=color, alpha=0.4, zorder=1)

    # ── Pooled effect line ────────────────────────────────────────────────────
    ax.axvline(pooled, color=BLUE, linewidth=1.6, linestyle="-",
               zorder=3, label=f"Pooled effect: {pooled:.3f}")
    ax.axvline(0, color=GREY, linewidth=0.8, linestyle=":",
               zorder=2, alpha=0.5, label="Null (0)")

    # ── Study scatter ─────────────────────────────────────────────────────────
    ax.scatter(eff, se, color=BLUE, s=45, alpha=0.82, zorder=5,
               edgecolors="white", linewidths=0.6, label=f"Studies (n={n})")

    # Study labels if n ≤ 20
    if n <= 20:
        for i, (x, y, lbl) in enumerate(zip(eff, se, result.study_labels)):
            ax.annotate(lbl, (x, y), fontsize=6.5, color=GREY,
                        xytext=(4, 0), textcoords="offset points", va="center")

    # ── Trim-and-fill imputed studies ─────────────────────────────────────────
    if show_fill and len(result.trim_fill.filled_effects) > 0:
        f_eff = result.trim_fill.filled_effects
        f_se  = result.trim_fill.filled_ses
        ax.scatter(f_eff, f_se, color=FILL_C, s=45, alpha=0.7, zorder=5,
                   edgecolors=FILL_C, linewidths=1.2, marker="D",
                   facecolors="none",
                   label=f"Imputed studies (n={len(f_eff)})")

    # ── Egger's regression line ───────────────────────────────────────────────
    if show_egger_line:
        # Regress effect on SE (approximate visualisation of Egger's line)
        se_plot = np.linspace(0, se_max, 100)
        # Egger line: effect = intercept * se + slope * se / se = intercept * se + slope
        # Plotted as: effect = b0 + b1 * se  (where b0 = slope from WLS, b1 = intercept)
        egger_line = result.egger.slope + result.egger.intercept * se_plot
        ax.plot(egger_line, se_plot, color=RED, linewidth=1.2,
                linestyle="--", zorder=4, alpha=0.7,
                label=f"Egger's line (p={result.egger.p_value:.3f})")

    # ── Annotation box ────────────────────────────────────────────────────────
    egger_sig  = "⚠ YES" if result.egger.significant  else "No"
    begg_sig   = "⚠ YES" if result.begg.significant   else "No"
    fill_n     = result.trim_fill.n_trimmed

    ann = (
        f"Egger's test:  p={result.egger.p_value:.3f}  bias={egger_sig}\n"
        f"Begg's test:   p={result.begg.p_value:.3f}  bias={begg_sig}\n"
        f"Trim & fill:   {fill_n} imputed studies\n"
        f"  Original:  {result.trim_fill.original_pooled:.3f} "
        f"[{result.trim_fill.original_pooled_ci[0]:.3f}, {result.trim_fill.original_pooled_ci[1]:.3f}]\n"
        f"  Adjusted:  {result.trim_fill.adjusted_pooled:.3f} "
        f"[{result.trim_fill.adjusted_pooled_ci[0]:.3f}, {result.trim_fill.adjusted_pooled_ci[1]:.3f}]\n"
        f"I² = {result.i_squared:.1f}%   τ² = {result.tau_squared:.4f}"
    )
    ax.text(0.02, 0.02, ann,
            transform=ax.transAxes, fontsize=7.5, va="bottom",
            fontfamily="monospace",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="white",
                      alpha=0.92, edgecolor="#cbd5e1"),
            color=BLACK, zorder=6)

    # ── Axes ──────────────────────────────────────────────────────────────────
    ax.invert_yaxis()   # SE increases downward (larger studies at top)
    ax.set_xlabel(effect_label, fontsize=10, color=GREY)
    ax.set_ylabel("Standard Error", fontsize=10, color=GREY)
    ax.set_ylim(bottom=se_max, top=-se_max * 0.02)

    plot_title = title or "Funnel Plot — Publication Bias Assessment"
    ax.set_title(plot_title, fontsize=11, fontweight="semibold",
                 color=BLACK, pad=8)

    ax.tick_params(colors=GREY, labelsize=8.5)
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.legend(loc="upper right", fontsize=7.5, framealpha=0.9,
              edgecolor="#cbd5e1")

    # ── Save ──────────────────────────────────────────────────────────────────
    out = Path(output)
    fig.savefig(out, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out
