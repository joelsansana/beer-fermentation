import numpy as np
import pytest

from beer_fermentation import impute
from beer_fermentation.model import AnalysisError


def test_linear_keeps_source_order_and_uses_last_value_at_replicated_time():
    x = [[np.nan], [3], [np.nan], [5], [8], [11]]
    actual = impute.linear(x, ["b", "a", "a", "a", "a", "a"], [0, 0, 0, 0, 2, 4])
    np.testing.assert_equal(actual[:, 0], [np.nan, 3, 5, 5, 8, 11])
    assert np.isnan(x[2][0])


def test_linear_neither_crosses_batches_nor_extrapolates():
    x = [[0], [np.nan], [4], [np.nan], [np.nan], [12]]
    y = impute.linear(x, ["a"] * 4 + ["b"] * 2, [0, 1, 2, 3, 0, 1])
    np.testing.assert_equal(y[:, 0], [0, 2, 4, np.nan, np.nan, 12])


def test_tsr_recovers_rank_one_relationship_without_changing_observed_cells():
    raw = np.array([[0, 1], [1, 3], [2, np.nan], [3, 7], [4, 9.0]])
    result = impute.trimmed_scores(raw, rank=1)
    observed = np.isfinite(raw)
    np.testing.assert_array_equal(result.values[observed], raw[observed])
    assert result.values[2, 1] == pytest.approx(5)
    assert result.converged


def test_tsr_reports_nonconvergence_and_rejects_unidentifiable_features():
    raw = [[0, 1], [1, np.nan], [2, 5], [3, 7]]
    assert not impute.trimmed_scores(raw, rank=1, max_iter=1).converged
    with pytest.raises(AnalysisError, match="entirely missing"):
        impute.trimmed_scores([[0, np.nan], [1, np.nan]], rank=1)
