import csv
import io
from pathlib import Path

from beer_fermentation.synthetic import synthetic_csv


def test_tracked_fixture_is_regenerated_exactly_and_has_independent_samples():
    content = synthetic_csv()
    assert (
        content.encode()
        == (Path(__file__).parents[1] / "data/synthetic/fermentation.csv").read_bytes()
    )
    rows = list(csv.DictReader(io.StringIO(content)))
    assert len({r["sample_id"] for r in rows}) == len(rows)
    assert len({(r["batch_id"], r["time"]) for r in rows}) < len(rows)
    assert any(not r["ethanol_g_l"] and float(r["time"]) == 8 for r in rows)


def test_planted_endpoint_yield_and_marker_effects_are_recoverable():
    rows = list(csv.DictReader(io.StringIO(synthetic_csv())))
    endpoint = {}
    for batch in (1, 8):
        matched = [r for r in rows if r["batch_id"] == f"demo-{batch:02}"]
        a, b = matched[0], matched[-1]
        formed = float(b["ethanol_g_l"]) - float(a["ethanol_g_l"])
        sugar_consumed = float(a["sugar_g_l"]) - float(b["sugar_g_l"])
        endpoint[batch] = (formed / sugar_consumed, float(b["diacetyl_mg_l"]))
    assert endpoint[1][0] > endpoint[8][0]
    assert endpoint[1][1] < endpoint[8][1]
