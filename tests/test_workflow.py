import csv
import json
from pathlib import Path

from beer_fermentation.cli import main

FIXTURE = Path(__file__).parents[1] / "data/synthetic/fermentation.csv"
FEATURES = ["--features", "sugar_g_l", "--features", "ethanol_g_l", "--features", "diacetyl_mg_l"]


def test_prepare_fpca_and_pls_commands(tmp_path):
    prepared = tmp_path / "linear.csv"
    assert (
        main(["prepare", str(FIXTURE), "--method", "linear", *FEATURES, "--output", str(prepared)])
        == 0
    )
    with prepared.open() as f:
        rows = list(csv.DictReader(f))
    with FIXTURE.open() as f:
        source = list(csv.DictReader(f))
    assert [r["sample_id"] for r in rows] == [r["sample_id"] for r in source]
    assert all(r["ethanol_g_l"] for r in rows)
    assert [r["extract_au"] for r in rows] == [r["extract_au"] for r in source]
    for i, method in enumerate(("fpca", "pls")):
        report = tmp_path / f"{method}.json"
        assert main([method, str(prepared), *FEATURES, "--output", str(report)]) == 0
        data = json.loads(report.read_text())
        if i == 0:
            assert data["method"] == "python-spline-fpca-alternative-not-jmp"
            assert len(data["variables"]["ethanol_g_l"]["scores"]) == 8
        else:
            assert data["policy"] == "leave-one-batch-out-fixed-rank"
            assert data["splits_sharing_batches"] == 0


def test_prepare_rejects_an_existing_destination(tmp_path):
    output = tmp_path / "no-overwrite.csv"
    output.write_text("leave intact\n")
    assert (
        main(
            [
                "prepare",
                str(FIXTURE),
                "--method",
                "tsr-python",
                "--rank",
                "2",
                *FEATURES,
                "--output",
                str(output),
            ]
        )
        == 2
    )
    assert output.read_text() == "leave intact\n"
