"""Linear interpolation and an independent Python TSR alternative."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .model import AnalysisError


def _matrix(values: ArrayLike) -> NDArray[np.float64]:
    x = np.asarray(values, dtype=float)
    if x.ndim != 2 or not x.size or np.isinf(x).any():
        raise AnalysisError("expected a nonempty measurement matrix without infinities")
    return x


def linear(values: ArrayLike, batch: ArrayLike, time: ArrayLike) -> NDArray[np.float64]:
    """Fill within batch; at identical times use the last observed record in input order."""
    x = _matrix(values)
    b, t = np.asarray(batch), np.asarray(time, dtype=float)
    if b.shape != (len(x),) or t.shape != b.shape or not np.isfinite(t).all():
        raise AnalysisError("expected one batch and finite time per row")
    filled = x.copy()
    for key in dict.fromkeys(b):
        rows = np.flatnonzero(b == key)
        rows = rows[np.argsort(t[rows], kind="stable")]
        for col in range(x.shape[1]):
            missing = np.isnan(x[rows, col])
            if not missing.any() or missing.all():
                continue
            known, absent = rows[~missing], rows[missing]
            filled[absent, col] = np.interp(
                t[absent], t[known], x[known, col], left=np.nan, right=np.nan
            )
    if np.isinf(filled).any():
        raise AnalysisError("linear interpolation exceeded numeric range")
    return filled


@dataclass(frozen=True, slots=True)
class TSRResult:
    values: NDArray[np.float64]
    iterations: int
    converged: bool


def trimmed_scores(
    values: ArrayLike, rank: int, max_iter: int = 1000, tol: float = 1e-8
) -> TSRResult:
    """Center-only, iterative PCA regression on scores trimmed to observed columns.

    This is not a port of the unavailable MATLAB function. Tolerance is the RMS
    update on missing cells, in input units. Observations are never replaced.
    """
    x = _matrix(values)
    n, p = x.shape
    if not 1 <= rank <= min(n - 1, p) or max_iter < 1 or not np.isfinite(tol) or tol <= 0:
        raise AnalysisError("invalid TSR rank, iteration limit or tolerance")
    missing = np.isnan(x)
    if not missing.any():
        return TSRResult(x.copy(), 0, True)
    if missing.all(axis=0).any() or missing.all(axis=1).any():
        raise AnalysisError("TSR cannot estimate an entirely missing row or feature")
    completed = np.where(missing, np.nanmean(x, axis=0), x)
    masks, groups = np.unique(missing, axis=0, return_inverse=True)
    for step in range(1, max_iter + 1):
        mean = completed.mean(axis=0)
        z = completed - mean
        if not np.isfinite(z).all():
            raise AnalysisError("TSR centering exceeded numeric range")
        try:
            _, _, loadings = np.linalg.svd(z, full_matrices=False)
            updated = completed.copy()
            for i, mask in enumerate(masks):
                if mask.any():
                    # Learn the relationship on the current completed matrix, but score
                    # each target row using only columns that are genuinely observed there.
                    scores = z[:, ~mask] @ loadings[:rank, ~mask].T
                    coef = np.linalg.lstsq(scores, z[:, mask], rcond=None)[0]
                    rows = np.flatnonzero(groups == i)
                    updated[np.ix_(rows, mask)] = scores[rows] @ coef + mean[mask]
        except np.linalg.LinAlgError:
            raise AnalysisError("TSR decomposition did not converge") from None
        delta = np.linalg.norm(updated[missing] - completed[missing]) / np.sqrt(missing.sum())
        if not np.isfinite(delta):
            raise AnalysisError("TSR update exceeded numeric range")
        completed = updated
        if delta <= tol:
            return TSRResult(completed, step, True)
    return TSRResult(completed, max_iter, False)
