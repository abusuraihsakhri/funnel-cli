"""
formatter.py
Terminal and markdown output for funnel analysis results.
"""

from __future__ import annotations
from .stats import FunnelResult


def format_terminal(result: FunnelResult) -> str:
    r = result
    e = r.egger
    b = r.begg
    tf = r.trim_fill

    e_flag  = "⚠  YES — possible publication bias" if e.significant else "No significant bias detected"
    b_flag  = "⚠  YES — possible publication bias" if b.significant else "No significant bias detected"

    lines = [
        "",
        "═" * 62,
        "  Funnel Plot — Publication Bias Analysis",
        "═" * 62,
        f"  Studies analysed : {len(r.effects)}",
        f"  Pooled effect    : {r.pooled_effect:+.4f}  (RE, DerSimonian-Laird)",
        f"  95% CI           : [{r.pooled_ci[0]:+.4f}, {r.pooled_ci[1]:+.4f}]",
        f"  I²               : {r.i_squared:.1f}%",
        f"  τ²               : {r.tau_squared:.4f}",
        "─" * 62,
        "  Egger's Test (weighted regression of std effect on precision)",
        f"  Intercept (bias) : {e.intercept:+.4f}  (SE {e.intercept_se:.4f})",
        f"  t-statistic      : {e.t_statistic:.3f}",
        f"  p-value          : {e.p_value:.6f}  {_stars(e.p_value)}",
        f"  Conclusion       : {e_flag}",
        "─" * 62,
        "  Begg's Test (Kendall rank correlation)",
        f"  Kendall's τ      : {b.tau:+.4f}",
        f"  z                : {b.z:.3f}",
        f"  p-value          : {b.p_value:.6f}  {_stars(b.p_value)}",
        f"  Conclusion       : {b_flag}",
        "─" * 62,
        "  Trim-and-Fill (Duval & Tweedie)",
        f"  Imputed studies  : {tf.n_trimmed}  (on {tf.side} side)",
        f"  Original pooled  : {tf.original_pooled:+.4f}  [{tf.original_pooled_ci[0]:+.4f}, {tf.original_pooled_ci[1]:+.4f}]",
        f"  Adjusted pooled  : {tf.adjusted_pooled:+.4f}  [{tf.adjusted_pooled_ci[0]:+.4f}, {tf.adjusted_pooled_ci[1]:+.4f}]",
        "═" * 62,
        "  Note: p < 0.10 is the conventional threshold for Egger's/Begg's.",
        "═" * 62,
        "",
    ]
    return "\n".join(lines)


def format_markdown(result: FunnelResult) -> str:
    r = result
    e = r.egger
    b = r.begg
    tf = r.trim_fill

    lines = [
        "## Funnel Plot — Publication Bias Analysis\n",
        f"**Studies:** {len(r.effects)}  |  "
        f"**Pooled effect (RE):** {r.pooled_effect:+.4f} "
        f"[{r.pooled_ci[0]:+.4f}, {r.pooled_ci[1]:+.4f}]  |  "
        f"**I²:** {r.i_squared:.1f}%  |  **τ²:** {r.tau_squared:.4f}\n",

        "### Egger's Test\n",
        "| Statistic | Value |",
        "|---|---|",
        f"| Intercept (bias) | {e.intercept:+.4f} (SE {e.intercept_se:.4f}) |",
        f"| t-statistic | {e.t_statistic:.3f} |",
        f"| p-value | {e.p_value:.6f} {_stars(e.p_value)} |",
        f"| Significant bias? | {'**Yes ⚠**' if e.significant else 'No'} |\n",

        "### Begg's Test\n",
        "| Statistic | Value |",
        "|---|---|",
        f"| Kendall's τ | {b.tau:+.4f} |",
        f"| z | {b.z:.3f} |",
        f"| p-value | {b.p_value:.6f} {_stars(b.p_value)} |",
        f"| Significant bias? | {'**Yes ⚠**' if b.significant else 'No'} |\n",

        "### Trim-and-Fill\n",
        "| | Value |",
        "|---|---|",
        f"| Imputed studies | {tf.n_trimmed} (on {tf.side} side) |",
        f"| Original pooled | {tf.original_pooled:+.4f} [{tf.original_pooled_ci[0]:+.4f}, {tf.original_pooled_ci[1]:+.4f}] |",
        f"| Adjusted pooled | {tf.adjusted_pooled:+.4f} [{tf.adjusted_pooled_ci[0]:+.4f}, {tf.adjusted_pooled_ci[1]:+.4f}] |\n",

        "> Note: p < 0.10 is the conventional significance threshold for Egger's and Begg's tests.",
    ]
    return "\n".join(lines)


def _stars(p: float) -> str:
    if p < 0.001: return "***"
    if p < 0.01:  return "**"
    if p < 0.05:  return "*"
    if p < 0.10:  return "†"
    return ""
