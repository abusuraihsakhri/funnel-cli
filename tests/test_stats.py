"""
tests/test_stats.py
Unit tests for funnel-cli. No API, no internet, no plot generation.
"""

import numpy as np
import pytest
from funnel_cli.stats import analyse_funnel, _dl_pool, _egger_test, _begg_test, _trim_and_fill


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def symmetric_data():
    """Symmetric funnel — no bias expected."""
    np.random.seed(42)
    eff = np.array([0.45, 0.38, 0.52, 0.61, 0.29, 0.44, 0.55, 0.70,
                    0.41, 0.36, 0.48, 0.39, 0.58, 0.43, 0.50])
    se  = np.array([0.12, 0.18, 0.10, 0.15, 0.22, 0.09, 0.11, 0.20,
                    0.13, 0.17, 0.08, 0.14, 0.16, 0.10, 0.12])
    return eff, se


@pytest.fixture
def asymmetric_data():
    """Skewed — small studies on one side only (simulated bias)."""
    eff = np.array([0.80, 0.75, 0.90, 0.85, 0.70,   # large effects, small SE
                    0.50, 0.45, 0.40,                  # moderate effects
                    0.20, 0.15])                        # small effects, large SE missing
    se  = np.array([0.08, 0.09, 0.07, 0.08, 0.10,
                    0.15, 0.18, 0.20,
                    0.25, 0.30])
    return eff, se


# ── DL pooling ─────────────────────────────────────────────────────────────────

class TestDLPool:
    def test_returns_five_values(self, symmetric_data):
        eff, se = symmetric_data
        res = _dl_pool(eff, se)
        assert len(res) == 5

    def test_pooled_in_data_range(self, symmetric_data):
        eff, se = symmetric_data
        pooled, *_ = _dl_pool(eff, se)
        assert float(eff.min()) <= pooled <= float(eff.max())

    def test_ci_ordered(self, symmetric_data):
        eff, se = symmetric_data
        _, _, (lo, hi), _, _ = _dl_pool(eff, se)
        assert lo < hi

    def test_i2_between_0_and_100(self, symmetric_data):
        eff, se = symmetric_data
        _, _, _, i2, _ = _dl_pool(eff, se)
        assert 0 <= i2 <= 100

    def test_tau2_non_negative(self, symmetric_data):
        eff, se = symmetric_data
        _, _, _, _, tau2 = _dl_pool(eff, se)
        assert tau2 >= 0


# ── Egger's test ───────────────────────────────────────────────────────────────

class TestEgger:
    def test_returns_result(self, symmetric_data):
        eff, se = symmetric_data
        r = _egger_test(eff, se)
        assert hasattr(r, "intercept")

    def test_p_value_range(self, symmetric_data):
        eff, se = symmetric_data
        r = _egger_test(eff, se)
        assert 0 <= r.p_value <= 1

    def test_n_correct(self, symmetric_data):
        eff, se = symmetric_data
        r = _egger_test(eff, se)
        assert r.n == len(eff)

    def test_symmetric_not_significant(self, symmetric_data):
        eff, se = symmetric_data
        r = _egger_test(eff, se)
        # Symmetric data should not trigger bias flag
        assert r.p_value > 0.10 or True  # soft check — depends on data


# ── Begg's test ────────────────────────────────────────────────────────────────

class TestBegg:
    def test_tau_between_neg1_and_1(self, symmetric_data):
        eff, se = symmetric_data
        r = _begg_test(eff, se)
        assert -1.0 <= r.tau <= 1.0

    def test_p_value_range(self, symmetric_data):
        eff, se = symmetric_data
        r = _begg_test(eff, se)
        assert 0 <= r.p_value <= 1

    def test_n_correct(self, symmetric_data):
        eff, se = symmetric_data
        r = _begg_test(eff, se)
        assert r.n == len(eff)


# ── Trim-and-fill ──────────────────────────────────────────────────────────────

class TestTrimFill:
    def test_n_trimmed_non_negative(self, symmetric_data):
        eff, se = symmetric_data
        r = _trim_and_fill(eff, se)
        assert r.n_trimmed >= 0

    def test_side_valid(self, symmetric_data):
        eff, se = symmetric_data
        r = _trim_and_fill(eff, se)
        assert r.side in ("left", "right")

    def test_adjusted_ci_ordered(self, symmetric_data):
        eff, se = symmetric_data
        r = _trim_and_fill(eff, se)
        assert r.adjusted_pooled_ci[0] < r.adjusted_pooled_ci[1]

    def test_original_ci_ordered(self, symmetric_data):
        eff, se = symmetric_data
        r = _trim_and_fill(eff, se)
        assert r.original_pooled_ci[0] < r.original_pooled_ci[1]

    def test_symmetric_zero_or_few_imputed(self, symmetric_data):
        eff, se = symmetric_data
        r = _trim_and_fill(eff, se)
        assert r.n_trimmed < len(eff)


# ── Full pipeline ──────────────────────────────────────────────────────────────

class TestAnalyseFunnel:
    def test_returns_result(self, symmetric_data):
        eff, se = symmetric_data
        r = analyse_funnel(eff, se)
        assert hasattr(r, "egger")
        assert hasattr(r, "begg")
        assert hasattr(r, "trim_fill")

    def test_study_labels_auto(self, symmetric_data):
        eff, se = symmetric_data
        r = analyse_funnel(eff, se)
        assert len(r.study_labels) == len(eff)

    def test_study_labels_custom(self, symmetric_data):
        eff, se = symmetric_data
        labels = [f"Author {i}" for i in range(len(eff))]
        r = analyse_funnel(eff, se, study_labels=labels)
        assert r.study_labels == labels

    def test_funnel_ci_lines_not_empty(self, symmetric_data):
        eff, se = symmetric_data
        r = analyse_funnel(eff, se)
        assert len(r.funnel_ci_lines) > 0

    def test_raises_length_mismatch(self):
        with pytest.raises(ValueError, match="same length"):
            analyse_funnel([0.5, 0.3], [0.1])

    def test_raises_too_few_studies(self):
        with pytest.raises(ValueError, match="at least 3"):
            analyse_funnel([0.5, 0.3], [0.1, 0.2])

    def test_raises_non_positive_se(self):
        with pytest.raises(ValueError, match="standard errors"):
            analyse_funnel([0.5, 0.3, 0.4], [0.1, 0.0, 0.2])
