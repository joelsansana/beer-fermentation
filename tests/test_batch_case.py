import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from beer_fermentation.batch_case import (
    CHECKPOINTS,
    END_HOUR,
    assess,
    reference_profile,
    synthetic_cases,
)


def test_two_similar_early_signals_end_with_different_actions():
    references, slow, low = synthetic_cases()
    profile = reference_profile(references)
    early = [assess(run, profile, as_of=48) for run in (slow, low)]
    assert [r.review_hour for r in early] == [48, 48]
    assert all(r.disposition == "in progress" and r.endpoint is None for r in early)
    late, deficient = (assess(run, profile, as_of=END_HOUR) for run in (slow, low))
    assert late.disposition == "slow, meets endpoint screen"
    assert deficient.disposition == "endpoint shortfall"
    assert late.endpoint.yield_g_g == pytest.approx(0.46, abs=1e-4)
    assert deficient.endpoint.yield_g_g == pytest.approx(0.34, abs=1e-4)
    assert deficient.endpoint.marker_mg_l > late.endpoint.marker_mg_l


def test_prefix_and_full_batch_give_same_result_at_replay_cutoff():
    runs, slow, _ = synthetic_cases()
    profile = reference_profile(runs)
    assert [p.hour for p in profile] == list(CHECKPOINTS)
    assert all(assess(r, profile, as_of=END_HOUR).review_hour is None for r in runs)
    cutoff = 48
    prefix = tuple(p for p in slow if p.hour <= cutoff)
    assert assess(slow, profile, as_of=cutoff) == assess(prefix, profile, as_of=cutoff)


def test_late_checkpoint_breaks_consecutive_rule_without_backfill():
    runs, slow, _ = synthetic_cases()
    profile = reference_profile(runs)
    late = tuple(replace(p, available_hour=25) if p.hour == 24 else p for p in slow)
    assert assess(late, profile, as_of=48).review_hour is None


def test_missing_or_unreleased_endpoint_is_never_an_endpoint_shortfall():
    runs, _, low = synthetic_cases()
    profile = reference_profile(runs)
    for batch in (low[:-1], (*low[:-1], replace(low[-1], available_hour=END_HOUR + 2))):
        outcome = assess(batch, profile, as_of=END_HOUR)
        assert outcome.disposition == "await endpoint data"
        assert outcome.endpoint is None
    assert assess(batch, profile, as_of=END_HOUR + 2).disposition == "endpoint shortfall"


def test_reference_rejects_misaligned_or_incomplete_histories():
    runs, *_ = synthetic_cases()
    with pytest.raises(ValueError, match="complete scheduled"):
        reference_profile((runs[0][:-1], *runs[1:]))


def test_replay_cli_keeps_endpoint_values_out_of_early_report():
    def replay(hour):
        return subprocess.check_output(
            [sys.executable, "-m", "beer_fermentation.batch_case", "--as-of", str(hour)],
            text=True,
        )

    early = replay(48)
    assert early.count("review at 48 h; in progress") == 2
    assert "0.34 g/g" not in early
    final = replay(168)
    assert "74.2 g/L" in final and "0.34 g/g" in final
    assert "endpoint shortfall" in final


def test_case_figure_regenerates_byte_for_byte(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "case.svg"
    subprocess.run(
        [sys.executable, str(root / "scripts/render_case_study.py"), "--output", str(output)],
        check=True,
    )
    assert output.read_bytes() == (root / "docs/figures/fermentation-case.svg").read_bytes()
