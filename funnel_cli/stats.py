"""
stats.py
Publication bias statistics for meta-analysis.

Implements:
  - Egger's test (weighted linear regression of effect / SE on precision 1/SE)
  - Begg's test  (rank correlation between standardised effect and variance)
  - Trim-and-fill (Duval & Tweedie) for estimating missing studies
  - Pooled effect (random-effects, DerSimonian-Laird) before and after fill

References:
  Egger M et al. Bias in meta-analysis detected by a simple, graphical test.
      BMJ. 1997;315(7109):629-634.
  Begg CB, Mazumdar M. Operating characteristics of a rank correlation test
      for publication bias. Biometrics. 1994;50(4):1088-1101.
  Duval S, Tweedie R. Trim and fill: A simple funnel-plot-based method of
      testing and adjusting for publication bias in meta-analysis.
      Biometrics. 2000;56(2):455-463.
"""

from __future__ import annotations
import numpy as np
from dataclasses import dataclass, field
from typing import Optional


# ── Result dataclasses ─────────────────────────────────────────────────────────

@dataclass
class EggerResult:
    """Egger's test result."""
    intercept: float          # bias (should be 0 under symmetry)
    intercept_se: float
    intercept_p: float        # p-value for intercept ≠ 0
    slope: float              # precision slope
    slope_se: float
    t_statistic: float
    p_value: float            # overall test p
    n: int
    significant: bool         # p < 0.10 (conventional threshold for Egger's)


@dataclass
class BeggResult:
    """Begg's rank correlation test result."""
    tau: float                # Kendall's tau
    z: float
    p_value: float
    n: int
    significant: bool         # p < 0.10


@dataclass
class TrimFillResult:
    """Trim-and-fill result."""
    n_trimmed: int                 # estimated number of missing studies
    side: str                      # "left" or "right"
    filled_effects: np.ndarray     # imputed effect sizes
    filled_ses: np.ndarray         # imputed standard errors
    original_pooled: float         # pooled effect before fill
    original_pooled_ci: tuple      # (lower, upper)
    adjusted_pooled: float         # pooled effect after fill
    adjusted_pooled_ci: tuple


@dataclass
class FunnelResult:
    """Full publication bias analysis result."""
    # Input data (may be normalised)
    effects: np.ndarray
    ses: np.ndarray
    study_labels: list[str]

    # Pooled effect
    pooled_effect: float
    pooled_se: float
    pooled_ci: tuple[float, float]
    i_squared: float
    tau_squared: float

    # Tests
    egger: EggerResult
    begg: BeggResult
    trim_fill: TrimFillResult

    # Pseudo-confidence intervals for funnel plot
    # list of (level_label, lower_effect_boundary, upper_effect_boundary) at each SE
    funnel_ci_lines: list[dict]  # for plotting


# ── Core analysis ──────────────────────────────────────────────────────────────

def analyse_funnel(
    effects: list[float] | np.ndarray,
    ses: list[float] | np.ndarray,
    study_labels: Optional[list[str]] = None,
) -> FunnelResult:
    """
    Run full publication bias analysis.

    Args:
        effects:       Effect sizes (e.g. log OR, log RR, SMD, MD).
        ses:           Standard errors of the effect sizes.
        study_labels:  Optional study labels.

    Returns:
        FunnelResult dataclass with all statistics and plot data.

    Raises:
        ValueError: If arrays differ in length or have < 3 studies.
    """
    eff = np.asarray(effects, dtype=float)
    se  = np.asarray(ses,     dtype=float)

    if len(eff) != len(se):
        raise ValueError(
            f"effects and ses must be the same length. Got {len(eff)} and {len(se)}."
        )
    if len(eff) < 3:
        raise ValueError("Need at least 3 studies for publication bias tests.")
    if np.any(se <= 0):
        raise ValueError("All standard errors must be > 0.")

    labels = study_labels or [f"Study {i+1}" for i in range(len(eff))]
    n = len(eff)

    # ── Random-effects pooled estimate (DerSimonian-Laird) ────────────────────
    pooled, pooled_se, pooled_ci, i2, tau2 = _dl_pool(eff, se)

    # ── Egger's test ──────────────────────────────────────────────────────────
    egger = _egger_test(eff, se)

    # ── Begg's test ───────────────────────────────────────────────────────────
    begg = _begg_test(eff, se)

    # ── Trim-and-fill ─────────────────────────────────────────────────────────
    tf = _trim_and_fill(eff, se)

    # ── Funnel plot CI lines (90%, 95%, 99%) ──────────────────────────────────
    from scipy import stats as sp_stats
    ci_levels = [
        {"level": "99%", "z": sp_stats.norm.ppf(0.995), "alpha": 0.06},
        {"level": "95%", "z": sp_stats.norm.ppf(0.975), "alpha": 0.10},
        {"level": "90%", "z": sp_stats.norm.ppf(0.95),  "alpha": 0.15},
    ]
    funnel_ci_lines = []
    se_max = float(np.max(se)) * 1.15
    se_range = np.linspace(0, se_max, 200)
    for ci in ci_levels:
        funnel_ci_lines.append({
            "level": ci["level"],
            "alpha": ci["alpha"],
            "se_range": se_range,
            "lower": pooled - ci["z"] * se_range,
            "upper": pooled + ci["z"] * se_range,
        })

    return FunnelResult(
        effects=eff,
        ses=se,
        study_labels=labels,
        pooled_effect=round(pooled, 4),
        pooled_se=round(pooled_se, 4),
        pooled_ci=(round(pooled_ci[0], 4), round(pooled_ci[1], 4)),
        i_squared=round(i2, 1),
        tau_squared=round(tau2, 4),
        egger=egger,
        begg=begg,
        trim_fill=tf,
        funnel_ci_lines=funnel_ci_lines,
    )


# ── DerSimonian-Laird random effects ──────────────────────────────────────────

def _dl_pool(eff, se):
    """DerSimonian-Laird random-effects meta-analysis."""
    from scipy import stats as sp_stats

    w_fe = 1 / se**2          # fixed-effects weights
    theta_fe = np.sum(w_fe * eff) / np.sum(w_fe)
    k = len(eff)

    # Q statistic
    Q = np.sum(w_fe * (eff - theta_fe)**2)

    # Tau-squared (between-study variance)
    C = np.sum(w_fe) - np.sum(w_fe**2) / np.sum(w_fe)
    tau2 = max(0.0, (Q - (k - 1)) / C)

    # Random-effects weights
    w_re = 1 / (se**2 + tau2)
    theta_re = np.sum(w_re * eff) / np.sum(w_re)
    se_re = np.sqrt(1 / np.sum(w_re))

    ci_lo = theta_re - 1.96 * se_re
    ci_hi = theta_re + 1.96 * se_re

    # I²
    i2 = max(0.0, (Q - (k - 1)) / Q * 100) if Q > 0 else 0.0

    return float(theta_re), float(se_re), (float(ci_lo), float(ci_hi)), float(i2), float(tau2)


# ── Egger's test ───────────────────────────────────────────────────────────────

def _egger_test(eff: np.ndarray, se: np.ndarray) -> EggerResult:
    """
    Egger's weighted regression test.
    Regress standardised effect (eff/se) on precision (1/se),
    using weights = 1/se² (i.e. precision²).

    Under no bias: intercept = 0.
    """
    from scipy import stats as sp_stats

    precision = 1 / se
    std_eff   = eff / se
    w         = precision**2   # weights

    n = len(eff)
    # WLS by transforming: multiply through by sqrt(w)
    sw  = np.sqrt(w)
    X   = np.column_stack([sw, sw * precision])   # [intercept col, slope col]
    y   = sw * std_eff

    # Solve via lstsq
    coefs, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    intercept, slope = coefs

    # Residuals and SE of coefficients
    y_hat = X @ coefs
    resid = y - y_hat
    s2    = np.sum(resid**2) / (n - 2) if n > 2 else 0.0
    try:
        cov   = s2 * np.linalg.inv(X.T @ X)
        int_se  = float(np.sqrt(cov[0, 0]))
        slp_se  = float(np.sqrt(cov[1, 1]))
    except np.linalg.LinAlgError:
        int_se = slp_se = float("nan")

    # t-test on intercept
    t_stat = float(intercept / int_se) if int_se > 0 else float("inf")
    p_int  = float(2 * sp_stats.t.sf(abs(t_stat), df=n - 2))

    return EggerResult(
        intercept=round(float(intercept), 4),
        intercept_se=round(int_se, 4),
        intercept_p=round(p_int, 6),
        slope=round(float(slope), 4),
        slope_se=round(slp_se, 4),
        t_statistic=round(t_stat, 3),
        p_value=round(p_int, 6),
        n=n,
        significant=p_int < 0.10,
    )


# ── Begg's test ────────────────────────────────────────────────────────────────

def _begg_test(eff: np.ndarray, se: np.ndarray) -> BeggResult:
    """Begg's rank correlation test (Kendall's tau between std effect and variance)."""
    from scipy import stats as sp_stats

    std_eff = eff / se
    var     = se**2
    tau, p  = sp_stats.kendalltau(std_eff, var)

    n = len(eff)
    # z approximation
    se_tau = np.sqrt(2 * (2 * n + 5) / (9 * n * (n - 1)))
    z = float(tau / se_tau) if se_tau > 0 else 0.0
    p_z = float(2 * sp_stats.norm.sf(abs(z)))

    return BeggResult(
        tau=round(float(tau), 4),
        z=round(z, 3),
        p_value=round(p_z, 6),
        n=n,
        significant=p_z < 0.10,
    )


# ── Trim-and-fill (Duval & Tweedie, L0 estimator) ─────────────────────────────

def _trim_and_fill(
    eff: np.ndarray,
    se: np.ndarray,
    max_iter: int = 50,
) -> TrimFillResult:
    """
    Duval & Tweedie trim-and-fill using L0 estimator.
    Imputes missing studies on the side opposite the skew.
    """
    n = len(eff)

    # Original pooled
    orig_pooled, orig_se, orig_ci, _, _ = _dl_pool(eff, se)

    # Determine which side is deficient (rank-based)
    ranks = np.argsort(np.argsort(eff)) + 1   # rank 1 = smallest
    rank_sum_left  = np.sum(ranks[eff < orig_pooled])
    rank_sum_right = np.sum(ranks[eff > orig_pooled])
    side = "left" if rank_sum_left < rank_sum_right else "right"

    # Iterative L0 estimator
    k0 = 0
    for _ in range(max_iter):
        # Centre effects around current pooled estimate
        centred = eff - orig_pooled
        if side == "left":
            # Trim the most extreme right studies
            signed_rank = np.argsort(np.abs(centred))[::-1]
        else:
            signed_rank = np.argsort(np.abs(centred))[::-1]

        # Estimate k0: number of asymmetric studies
        n_k = len(eff)
        T_n = np.sum(np.abs(
            np.argsort(np.argsort(np.abs(centred))) + 1
            - (n_k + 1) / 2
        ) * np.sign(centred))
        k0_new = max(0, int(np.round(
            (4 * T_n - n_k * (n_k + 1) / 2) / (n_k * (n_k + 1))
            if n_k > 1 else 0
        )))
        if k0_new == k0:
            break
        k0 = k0_new

    k0 = min(k0, n - 1)   # cannot trim more than we have

    # Impute k0 mirror studies
    if k0 > 0:
        # Sort effects
        sorted_idx = np.argsort(eff)
        if side == "right":
            # Missing studies should be to the left — mirror rightmost
            mirror_idx = sorted_idx[-(k0):]
            mirror_eff = 2 * orig_pooled - eff[mirror_idx]
            mirror_se  = se[mirror_idx]
        else:
            mirror_idx = sorted_idx[:k0]
            mirror_eff = 2 * orig_pooled - eff[mirror_idx]
            mirror_se  = se[mirror_idx]

        filled_eff = np.concatenate([eff, mirror_eff])
        filled_se  = np.concatenate([se,  mirror_se])
        adj_pooled, adj_se, adj_ci, _, _ = _dl_pool(filled_eff, filled_se)
    else:
        mirror_eff = np.array([])
        mirror_se  = np.array([])
        adj_pooled, adj_se, adj_ci = orig_pooled, orig_se, orig_ci

    return TrimFillResult(
        n_trimmed=k0,
        side=side,
        filled_effects=mirror_eff,
        filled_ses=mirror_se,
        original_pooled=round(orig_pooled, 4),
        original_pooled_ci=(round(orig_ci[0], 4), round(orig_ci[1], 4)),
        adjusted_pooled=round(adj_pooled, 4),
        adjusted_pooled_ci=(round(adj_ci[0], 4), round(adj_ci[1], 4)),
    )
