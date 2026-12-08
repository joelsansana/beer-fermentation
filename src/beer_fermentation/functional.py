"""Univariate functional PCA: Python alternative, not a JMP implementation."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.interpolate import CubicSpline, make_smoothing_spline

from .model import AnalysisError


@dataclass(frozen=True, slots=True)
class FunctionalPCA:
    batch_ids: tuple[str, ...]
    grid: NDArray[np.float64]
    curves: NDArray[np.float64]
    mean: NDArray[np.float64]
    eigenfunctions: NDArray[np.float64]
    scores: NDArray[np.float64]
    variance_ratio: NDArray[np.float64]
    summaries: tuple[dict[str, float], ...]


def fit_fpca(
    values: ArrayLike,
    batch: ArrayLike,
    time: ArrayLike,
    *,
    n_components: int = 3,
    grid_size: int = 101,
    smoothing: float = 0.001,
) -> FunctionalPCA:
    """Average replicates, fit curves, and perform quadrature-weighted PCA on shared support."""
    y, b, t = np.asarray(values, dtype=float), np.asarray(batch), np.asarray(time, dtype=float)
    if (
        y.ndim != 1
        or b.shape != y.shape
        or t.shape != y.shape
        or not np.isfinite(t).all()
        or np.isinf(y).any()
    ):
        raise AnalysisError("expected one numeric observation, batch, and finite time per row")
    keys = tuple(dict.fromkeys(b.tolist()))
    if len(keys) < 2 or grid_size < 5 or n_components < 1:
        raise AnalysisError("FPCA needs at least two batches, five grid points and one component")
    if not np.isfinite(smoothing) or smoothing < 0:
        raise AnalysisError("FPCA smoothing must be finite and nonnegative")
    profiles = []
    for key in keys:
        keep = (b == key) & np.isfinite(y)
        unique, inv, counts = np.unique(t[keep], return_inverse=True, return_counts=True)
        if len(unique) < 4:
            raise AnalysisError("FPCA requires four distinct measured times per batch and feature")
        profiles.append((unique, np.bincount(inv, weights=y[keep]) / counts))
    lo = max(x[0] for x, _ in profiles)
    hi = min(x[-1] for x, _ in profiles)
    if hi <= lo:
        raise AnalysisError("batch observation windows do not overlap")
    grid = np.linspace(lo, hi, grid_size)
    curves = []
    for x, mean in profiles:
        # SciPy's smoothing spline needs five nodes. Four nodes use the interpolating
        # natural cubic instead, rather than inventing a fifth measurement.
        try:
            curve = (
                make_smoothing_spline(x, mean, lam=smoothing)
                if len(x) >= 5
                else CubicSpline(x, mean, bc_type="natural", extrapolate=False)
            )
            curves.append(curve(grid))
        except (ValueError, np.linalg.LinAlgError) as exc:
            raise AnalysisError("could not fit a functional curve") from exc
    curve_values = np.asarray(curves)
    mean = curve_values.mean(axis=0)
    weights = np.full(grid_size, (hi - lo) / (grid_size - 1))
    weights[[0, -1]] *= 0.5
    roots = np.sqrt(weights)
    try:
        _, s, axes = np.linalg.svd((curve_values - mean) * roots, full_matrices=False)
    except np.linalg.LinAlgError:
        raise AnalysisError("FPCA SVD did not converge") from None
    if not np.isfinite(s).all():
        raise AnalysisError("FPCA exceeded numeric range")
    k = min(n_components, len(keys) - 1, grid_size)
    raw_eigenfunctions = axes[:k] / roots
    # Orient signs by weighted integral; for near-zero integrals use the largest loading.
    integrated = raw_eigenfunctions @ weights
    pivots = np.abs(raw_eigenfunctions).argmax(axis=1)
    direction = np.where(
        np.abs(integrated) > 1e-12 * np.sqrt(hi - lo),
        integrated,
        raw_eigenfunctions[np.arange(k), pivots],
    )
    eigenfunctions = raw_eigenfunctions * np.where(direction < 0, -1, 1)[:, None]
    scores = ((curve_values - mean) * weights) @ eigenfunctions.T
    fraction = (s / s[0]) ** 2 if s[0] else np.zeros_like(s)
    ratios = fraction[:k] / fraction.sum() if s[0] else fraction[:k]
    summaries = tuple(
        {
            "time_mean": float(row @ weights / (hi - lo)),
            "min_on_grid": float(row.min()),
            "max_on_grid": float(row.max()),
            "start_on_overlap": float(row[0]),
            "end_on_overlap": float(row[-1]),
        }
        for row in curve_values
    )
    return FunctionalPCA(keys, grid, curve_values, mean, eigenfunctions, scores, ratios, summaries)
