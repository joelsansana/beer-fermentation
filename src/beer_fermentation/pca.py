"""Standardized PCA using a thin SVD, without key or provenance metadata."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .model import AnalysisError

SCALING_DDOF = 1
VARIANCE_DDOF = 1
SIGN_CONVENTION = "largest absolute loading nonnegative; signs and tied eigenspaces are not unique"
COMPONENT_BOUND = "min(observations - 1, features)"


@dataclass(frozen=True, slots=True)
class PCA:
    variance_ratio: NDArray[np.float64]
    scores: NDArray[np.float64]


def fit_pca(values: ArrayLike) -> PCA:
    matrix = np.asarray(values, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[0] < 2 or matrix.shape[1] < 1:
        raise AnalysisError("PCA requires at least two observations and one feature")
    if not np.isfinite(matrix).all():
        raise AnalysisError("PCA features must be finite numeric")
    constant = np.flatnonzero(matrix.min(axis=0) == matrix.max(axis=0))
    if constant.size:
        raise AnalysisError(f"constant feature at selected feature position {constant[0] + 1}")

    # Power-of-two prescaling is algebraically neutral after standardization. It avoids
    # overflow for extreme finite inputs and keeps subnormal-only features usable.
    _, exponent = np.frexp(np.max(np.abs(matrix), axis=0))
    with np.errstate(under="ignore"):
        bounded = np.ldexp(matrix, -exponent)
    # Subtract an anchor before the mean so nearly equal values retain small differences.
    shifted = bounded - bounded[0]
    centered = shifted - shifted.mean(axis=0)
    standardized = centered / np.sqrt(
        np.sum(centered**2, axis=0) / (matrix.shape[0] - SCALING_DDOF)
    )

    try:
        left, singular, right = np.linalg.svd(standardized, full_matrices=False)
    except np.linalg.LinAlgError:
        raise AnalysisError("PCA SVD did not converge") from None
    n, p = matrix.shape
    k = min(n - 1, p)
    variances = singular**2 / (n - VARIANCE_DDOF)
    pivots = np.abs(right[:k]).argmax(axis=1)
    signs = np.where(right[np.arange(k), pivots] < 0, -1.0, 1.0)
    return PCA(variances[:k] / variances.sum(), left[:, :k] * (singular[:k] * signs))
