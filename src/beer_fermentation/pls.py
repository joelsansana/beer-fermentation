"""PLS and VIP for elapsed-day prediction, with explicit split policies."""

import numpy as np
from numpy.typing import ArrayLike
from sklearn.cross_decomposition import PLSRegression
from sklearn.model_selection import GridSearchCV, LeaveOneGroupOut, TimeSeriesSplit
from sklearn.preprocessing import StandardScaler

from .model import AnalysisError


def _inputs(values: ArrayLike, day: ArrayLike, batch: ArrayLike):
    x, y, b = np.asarray(values, dtype=float), np.asarray(day, dtype=float), np.asarray(batch)
    if (
        x.ndim != 2
        or not x.shape[1]
        or len(x) < 2
        or y.shape != (len(x),)
        or b.shape != y.shape
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
    ):
        raise AnalysisError("PLS requires complete numeric features and elapsed day for each row")
    return x, y, b


def _vip(model: PLSRegression) -> list[float] | None:
    t, w, q = model.x_scores_, model.x_weights_, model.y_loadings_
    ss = (t**2).sum(axis=0) * (q**2).sum(axis=0)
    w2 = w**2
    norm = w2.sum(axis=0)
    if not ss.sum():
        return None  # A constant response has no explained sum of squares.
    fractions = np.divide(w2, norm, out=np.zeros_like(w2), where=norm != 0)
    return np.sqrt(len(w) * (fractions @ ss) / ss.sum()).tolist()


def historical_day(
    values: ArrayLike,
    day: ArrayLike,
    batch: ArrayLike,
    *,
    scaling: str,
    candidates: tuple[int, ...],
    n_splits: int = 30,
) -> dict:
    """Historical reproduction only: full-table scaling and row-order split leak information."""
    x, y, b = _inputs(values, day, batch)
    if scaling == "batch-aligned":
        keys = tuple(dict.fromkeys(b))
        if len(x) % len(keys):
            raise AnalysisError("batch-aligned scaling requires equal ordered batch grids")
        slots = len(x) // len(keys)
        if not np.array_equal(b, np.repeat(keys, slots)) or not np.all(
            y.reshape(len(keys), slots) == y[:slots]
        ):
            raise AnalysisError("batch-aligned scaling requires equal ordered batch grids")
        # Historical positional alignment: there is no verified replicate pairing.
        z = StandardScaler().fit_transform(x.reshape(len(keys), -1)).reshape(x.shape)
    elif scaling == "observation":
        z = StandardScaler().fit_transform(x)
    else:
        raise AnalysisError("unknown historical PLS scaling")
    centered = y - y.mean()
    if n_splits < 2 or n_splits >= len(x):
        raise AnalysisError("invalid historical PLS split count")
    folds = list(TimeSeriesSplit(n_splits=n_splits).split(z))
    if not candidates or not all(1 <= k <= min(x.shape[1], len(folds[0][0])) for k in candidates):
        raise AnalysisError("PLS components exceed available features or training rows")
    grid_search = GridSearchCV(
        PLSRegression(),
        {"n_components": list(candidates)},
        scoring="neg_root_mean_squared_error",
        cv=folds,
        error_score="raise",
    )
    grid_search.fit(z, centered)
    return {
        "policy": "historical-row-order-not-unseen-batch-validation",
        "scaling": scaling,
        "target": "elapsed day",
        "n_components": int(grid_search.best_params_["n_components"]),
        "n_splits": len(folds),
        "rmse": float(-grid_search.best_score_),
        "in_sample_rmse": float(np.sqrt(np.mean((grid_search.predict(z).ravel() - centered) ** 2))),
        "splits_sharing_batches": sum(bool(set(b[tr]) & set(b[te])) for tr, te in folds),
        "vip": _vip(grid_search.best_estimator_),
    }


def grouped_day(values: ArrayLike, day: ArrayLike, batch: ArrayLike, *, n_components: int) -> dict:
    """Leave one batch out with fixed rank; only use independently prepared inputs."""
    x, y, b = _inputs(values, day, batch)
    keys, counts = np.unique(b, return_counts=True)
    if len(keys) < 2 or not 1 <= n_components <= min(x.shape[1], len(x) - counts.max() - 1):
        raise AnalysisError("not enough batches, rows or features for grouped PLS at this rank")
    prediction = np.empty_like(y)
    fold_rmse = []
    for tr, te in LeaveOneGroupOut().split(x, y, b):
        model = PLSRegression(n_components=n_components).fit(x[tr], y[tr])
        prediction[te] = model.predict(x[te]).ravel()
        fold_rmse.append(float(np.sqrt(np.mean((prediction[te] - y[te]) ** 2))))
    return {
        "policy": "leave-one-batch-out-fixed-rank",
        "target": "elapsed day",
        "n_components": n_components,
        "test_batch_count": len(keys),
        "splits_sharing_batches": 0,
        "rmse": float(np.sqrt(np.mean((prediction - y) ** 2))),
        "mean_batch_rmse": float(np.mean(fold_rmse)),
        "vip": _vip(PLSRegression(n_components=n_components).fit(x, y)),
    }
