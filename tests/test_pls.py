import numpy as np
import pytest

from beer_fermentation import pls
from beer_fermentation.model import AnalysisError


def test_grouped_pls_holds_out_complete_batches_and_recovers_linear_target():
    batch = np.repeat(["c", "b", "a"], 8)
    y = np.tile(np.arange(8), 3)
    x = np.column_stack([3 * y + 2, 10 - y])
    report = pls.grouped_day(x, y, batch, n_components=1)
    assert report["rmse"] == pytest.approx(0, abs=1e-12)
    assert report["test_batch_count"] == 3
    assert report["splits_sharing_batches"] == 0
    assert report["vip"] == pytest.approx([1, 1])


def test_historical_modes_use_row_order_and_report_batch_overlap():
    t = np.tile(np.arange(8), 5)
    batch = np.repeat(np.arange(5), 8)
    rng = np.random.default_rng(42)
    x = np.column_stack((2 * t + rng.normal(size=t.size), rng.normal(size=(t.size, 2))))
    report = pls.historical_day(x, t, batch, scaling="batch-aligned", candidates=(1, 2), n_splits=4)
    assert report["splits_sharing_batches"] == 0
    assert report["n_components"] in (1, 2)
    assert np.isfinite(report["vip"]).all()
    with pytest.raises(AnalysisError, match="grid"):
        pls.historical_day(
            x[:-1], t[:-1], batch[:-1], scaling="batch-aligned", candidates=(1,), n_splits=4
        )
