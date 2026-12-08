"""Compose analysis results with observation keys and caller-supplied provenance."""

from .model import Columns, Table, validate_table
from .pca import COMPONENT_BOUND, SCALING_DDOF, SIGN_CONVENTION, VARIANCE_DDOF, fit_pca

VARIANTS = ("linear", "tsr", "tsr-python")


def build_report(table: Table, variant: str) -> dict:
    result = fit_pca([row.values for row in table.observations])
    return {
        "variant": variant,
        "dimensions": {
            "observations": len(table.observations),
            "features": len(table.features),
            "components": result.scores.shape[1],
        },
        "features": list(table.features),
        "pca": {
            "centered": True,
            "scaling": "per-feature sample standard deviation",
            "scaling_ddof": SCALING_DDOF,
            "variance_ddof": VARIANCE_DDOF,
            "component_bound": COMPONENT_BOUND,
            "sign_convention": SIGN_CONVENTION,
        },
        "explained_variance_ratio": result.variance_ratio.tolist(),
        "scores": [
            {
                "batch_id": row.batch_id,
                "time": row.time,
                "sample_id": row.sample_id,
                "components": components,
            }
            for row, components in zip(table.observations, result.scores.tolist(), strict=True)
        ],
    }


def demo_report() -> dict:
    features = ("invented_a", "invented_b", "invented_c")
    # Two signals share a planted between-batch contrast. The third is orthogonal.
    records = [("batch_id", "time", "sample_id", *features)]
    for index, (contrast, orthogonal) in enumerate([(-1, -1), (-1, 1), (1, -1), (1, 1)]):
        batch = "demo-A" if contrast < 0 else "demo-B"
        records.append(
            (
                batch,
                str(index % 2),
                f"demo-{index + 1}",
                str(20 + contrast),
                str(100 + 7 * contrast),
                str(5 + orthogonal),
            )
        )
    return build_report(validate_table(records, Columns(features)), "linear")
