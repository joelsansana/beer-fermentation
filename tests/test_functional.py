import numpy as np
import pytest

from beer_fermentation import functional
from beer_fermentation.model import AnalysisError


def test_fpca_has_one_score_per_batch_and_recovers_affine_curves():
    t = np.tile([0, 1, 2, 2, 3], 3)
    group = np.repeat(["c", "a", "b"], 5)
    x = np.concatenate([2 * t[:5] + intercept for intercept in [5, 1, 3]]).astype(float)
    x[2:4] += [-1, 1]  # Same-time observations are averaged explicitly.
    result = functional.fit_fpca(x, group, t, n_components=1, grid_size=17)
    assert result.batch_ids == ("c", "a", "b")
    np.testing.assert_allclose(result.mean, 2 * result.grid + 3, atol=1e-10)
    np.testing.assert_allclose(result.scores[:, 0], np.sqrt(3) * np.array([2, -2, 0]), atol=1e-10)
    np.testing.assert_allclose(result.variance_ratio, [1])
    assert result.summaries[0]["time_mean"] == pytest.approx(8)
    assert np.trapezoid(result.eigenfunctions[0] ** 2, result.grid) == pytest.approx(1)


def test_fpca_uses_common_support_only():
    result = functional.fit_fpca(
        [0, 1, 2, 3, 2, 3, 4, 5],
        ["a"] * 4 + ["b"] * 4,
        [0, 1, 2, 3, 1, 2, 3, 4],
        n_components=1,
    )
    assert result.grid[[0, -1]].tolist() == [1, 3]
    with pytest.raises(AnalysisError, match="overlap"):
        functional.fit_fpca(np.arange(8), ["a"] * 4 + ["b"] * 4, np.arange(8))
