"""Synthetic replay of a scheduled fermentation review, not a plant-release rule."""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from math import exp

END_HOUR = 168
CHECKPOINTS = tuple(range(0, END_HOUR + 1, 24))
REVIEW_MARGIN_G_L = 4.0  # Illustrative; agree with process and QA before using a plant rule.
MIN_CONVERSION_G_L = 72.0
MIN_YIELD_G_G = 0.40


@dataclass(frozen=True)
class Sample:
    hour: int  # time since batch start
    available_hour: int  # when this synthetic measurement became visible
    sugar_g_l: float
    ethanol_g_l: float
    marker_mg_l: float


@dataclass(frozen=True)
class ReferencePoint:
    hour: int
    low: float
    high: float


@dataclass(frozen=True)
class Endpoint:
    consumed_g_l: float
    yield_g_g: float | None
    marker_mg_l: float


@dataclass(frozen=True)
class Outcome:
    review_hour: int | None
    disposition: str
    endpoint: Endpoint | None = None


def synthetic_cases() -> tuple[
    tuple[tuple[Sample, ...], ...], tuple[Sample, ...], tuple[Sample, ...]
]:
    """Six invented reference batches and two candidates; no archive input or parameter fit."""

    def run(
        capacity: float, tau: float, yield_g_g: float, finish_marker: float
    ) -> tuple[Sample, ...]:
        samples = []
        for h in CHECKPOINTS:
            consumed = capacity * (1 - exp(-h / tau))
            marker = finish_marker + (0.25 - finish_marker) * exp(-h / 35)
            samples.append(
                Sample(
                    h,
                    h,
                    round(96 - consumed, 2),
                    round(1 + yield_g_g * consumed, 2),
                    round(marker, 3),
                )
            )
        return tuple(samples)

    references = tuple(
        run(cap, tau, 0.46, 0.07)
        for cap, tau in (
            (75, 25),
            (76, 24),
            (77, 26),
            (76, 28),
            (77, 29),
            (75, 27),
        )
    )
    return references, run(76, 45, 0.46, 0.07), run(60, 33, 0.34, 0.21)


def reference_profile(batches: Sequence[Sequence[Sample]]) -> tuple[ReferencePoint, ...]:
    """Min–max of sugar depletion from preselected comparable, completed batches."""
    if len(batches) < 2 or any(tuple(p.hour for p in batch) != CHECKPOINTS for batch in batches):
        raise ValueError("reference batches must have complete scheduled checkpoints")
    result = []
    for i, hour in enumerate(CHECKPOINTS):
        depleted = [batch[0].sugar_g_l - batch[i].sugar_g_l for batch in batches]
        result.append(ReferencePoint(hour, min(depleted), max(depleted)))
    return tuple(result)


def assess(samples: Sequence[Sample], profile: Sequence[ReferencePoint], *, as_of: int) -> Outcome:
    """Evaluate only available data; do not infer missing checkpoints or endpoint measurements."""
    if as_of < 0 or tuple(p.hour for p in profile) != CHECKPOINTS:
        raise ValueError("a nonnegative cutoff and a complete reference profile are required")
    visible = {p.hour: p for p in samples if p.available_hour <= as_of and p.hour <= as_of}
    if len(visible) != sum(p.available_hour <= as_of and p.hour <= as_of for p in samples):
        raise ValueError("expected one reviewed measurement per checkpoint")
    start = visible.get(0)
    streak, first = 0, None
    for point in profile[1:]:
        if point.hour > as_of:
            break
        p = visible.get(point.hour)
        if (
            start is not None
            and start.available_hour <= 0
            and p is not None
            and p.available_hour <= point.hour
            and start.sugar_g_l - p.sugar_g_l < point.low - REVIEW_MARGIN_G_L
        ):
            streak += 1
            if streak == 2 and first is None:
                first = point.hour
        else:
            streak = 0
    if as_of < END_HOUR:
        return Outcome(first, "in progress")
    finish = visible.get(END_HOUR)
    if start is None or finish is None:
        return Outcome(first, "await endpoint data")
    consumed = start.sugar_g_l - finish.sugar_g_l
    # The demo assumes constant liquid volume. This ratio is not ABV.
    yield_g_g = (finish.ethanol_g_l - start.ethanol_g_l) / consumed if consumed > 0 else None
    result = Endpoint(consumed, yield_g_g, finish.marker_mg_l)
    if consumed < MIN_CONVERSION_G_L or yield_g_g is None or yield_g_g < MIN_YIELD_G_G:
        return Outcome(first, "endpoint shortfall", result)
    return Outcome(
        first,
        "slow, meets endpoint screen" if first is not None else "meets endpoint screen",
        result,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=int, required=True, help="elapsed hours at replay cutoff")
    args = parser.parse_args()
    if args.as_of < 0:
        parser.error("--as-of must be nonnegative")
    refs, candidate_a, candidate_b = synthetic_cases()
    profile = reference_profile(refs)
    print(f"Synthetic replay | as of {args.as_of} h | {len(refs)} reference batches")
    for name, run in (("Candidate A", candidate_a), ("Candidate B", candidate_b)):
        outcome = assess(run, profile, as_of=args.as_of)
        review = (
            "no review yet"
            if outcome.review_hour is None
            else (f"review at {outcome.review_hour} h")
        )
        print(f"{name}: {review}; {outcome.disposition}")
        if outcome.endpoint is not None:
            p = outcome.endpoint
            yld = "undefined" if p.yield_g_g is None else f"{p.yield_g_g:.2f} g/g"
            print(
                f"  Sugar consumed: {p.consumed_g_l:.1f} g/L | Apparent ethanol yield: {yld}"
                f" | Diacetyl marker: {p.marker_mg_l:.3f} mg/L"
            )


if __name__ == "__main__":
    main()
