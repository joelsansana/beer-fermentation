import json
import os
import subprocess
import sys

import pytest

HEADER = "batch_id,time,sample_id,x,y\n"
# In deliberately unsorted order. The first and last observations share batch/time.
# Centered x = [-1, -1, 1, 1], centered y = [-2, 0, 0, 2].
DATA = HEADER + "B,2,id-3,-1,-2\nA,1,id-1,-1,0\nB,1,id-2,1,0\nB,2,id-4,1,2\n"


def cli(sandbox, *args):
    return subprocess.run(
        [sys.executable, "-B", "-m", "beer_fermentation", *map(str, args)],
        cwd=sandbox,
        capture_output=True,
        text=True,
        check=False,
    )


def analysis(sandbox, source, output, variant="linear", *options):
    return cli(sandbox, "analyze", source, "--variant", variant, "--output", output, *options)


def require_success(result):
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""


def test_standardized_pca_and_observation_keys(sandbox):
    source, output = sandbox / "prepared.csv", sandbox / "pca.json"
    source.write_text(DATA, encoding="utf-8")
    result = analysis(sandbox, source, output, "linear", "--features", "y", "--features", "x")
    require_success(result)
    assert result.stdout == ""
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["variant"] == "linear"
    assert report["features"] == ["y", "x"]
    assert report["dimensions"] == {"observations": 4, "features": 2, "components": 2}
    assert report["pca"]["scaling_ddof"] == report["pca"]["variance_ddof"] == 1
    # Standardized covariance is [[1, 1/sqrt(2)], [1/sqrt(2), 1]].
    # Its eigenvalues are 1 +/- 1/sqrt(2), and their sum is 2.
    rho = 1 / 2**0.5
    assert report["explained_variance_ratio"] == pytest.approx([(1 + rho) / 2, (1 - rho) / 2])
    scores = report["scores"]
    assert [(r["batch_id"], r["time"], r["sample_id"]) for r in scores] == [
        ("B", "2", "id-3"),
        ("A", "1", "id-1"),
        ("B", "1", "id-2"),
        ("B", "2", "id-4"),
    ]
    pc1, pc2 = zip(*(r["components"] for r in scores), strict=True)
    assert sum(pc1) == pytest.approx(0.0, abs=1e-14)
    assert sum(pc2) == pytest.approx(0.0, abs=1e-14)
    assert sum(a * b for a, b in zip(pc1, pc2, strict=True)) == pytest.approx(0.0, abs=1e-14)
    assert sum(x * x for x in pc1) / 3 == pytest.approx(1 + rho)
    assert sum(x * x for x in pc2) / 3 == pytest.approx(1 - rho)


def test_provenance_is_explicit_only(sandbox):
    source = sandbox / "looks-like-linear.csv"
    source.write_text(DATA, encoding="utf-8")
    reports = []
    for variant in ("linear", "tsr"):
        output = sandbox / f"{variant}.json"
        require_success(analysis(sandbox, source, output, variant, "--features", "x"))
        report = json.loads(output.read_text(encoding="utf-8"))
        assert report.pop("variant") == variant
        reports.append(report)
    assert reports[0] == reports[1]
    for options in ([], ["--variant", "other"]):
        output = sandbox / "bad.json"
        result = cli(sandbox, "analyze", source, "--output", output, "--features", "x", *options)
        assert result.returncode != 0
        assert "--variant" in result.stderr
        assert not output.exists()


def test_column_mapping_exact_times_and_component_bound(sandbox):
    source, output = sandbox / "prepared.csv", sandbox / "pca.json"
    source.write_text(
        '\ufefflot,clock,key,"a,b",z,unused\n'
        " B ,9007199254740993,key-2,1,3,ignored\n"
        " B ,9007199254740992,key-1,2,4,\n",
        encoding="utf-8",
    )
    result = analysis(
        sandbox,
        source,
        output,
        "tsr",
        "--batch-column",
        "lot",
        "--time-column",
        "clock",
        "--sample-column",
        "key",
        "--features",
        "a,b",
        "--features",
        "z",
    )
    require_success(result)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["dimensions"] == {"observations": 2, "features": 2, "components": 1}
    assert report["features"] == ["a,b", "z"]
    assert report["explained_variance_ratio"] == pytest.approx([1.0])
    assert [(r["batch_id"], r["time"], r["sample_id"]) for r in report["scores"]] == [
        (" B ", "9007199254740993", "key-2"),
        (" B ", "9007199254740992", "key-1"),
    ]


def test_quoted_keys_survive_multiline_csv_records(sandbox):
    source, output = sandbox / "prepared.csv", sandbox / "pca.json"
    source.write_bytes(
        b'batch_id,time,sample_id,x\r\n"A, B",1.0,"invented\r\n""one""",3\r\nB,1,id-2,4'
    )
    require_success(analysis(sandbox, source, output, "linear", "--features", "x"))
    scores = json.loads(output.read_text(encoding="utf-8"))["scores"]
    assert [(r["batch_id"], r["time"], r["sample_id"]) for r in scores] == [
        ("A, B", "1.0", 'invented\r\n"one"'),
        ("B", "1", "id-2"),
    ]


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        (b"", "header"),
        (b"\xff", "UTF-8"),
        ("batch_id,time,sample_id,x,x\n", "duplicate header"),
        ("batch_id,time,sample_id,x, x\n", "header names"),
        ("batch_id,time,sample_id,x,\n", "header names"),
        ("batch_id,time,sample_id,other,y\n", "missing required column"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,3\n", "row width"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,3,4,5\n", "row width"),
        (HEADER + "\n", "row width"),
        (HEADER + 'SECRET_BATCH,1,SECRET_SAMPLE,"3,4\n', "malformed CSV"),
        (HEADER + 'SECRET_BATCH,1,SECRET_SAMPLE,3,ab"cd\n', "malformed CSV"),
        (HEADER + " ,1,SECRET_SAMPLE,3,4\n", "batch ID"),
        (HEADER + "SECRET_BATCH,1, ,3,4\n", "sample ID"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,3,4\nB,2,SECRET_SAMPLE,4,5\n", "duplicate sample"),
        (HEADER + "SECRET_BATCH,NaN,SECRET_SAMPLE,3,4\n", "timestamp"),
        (HEADER + "SECRET_BATCH,1e999,SECRET_SAMPLE,3,4\n", "timestamp"),
        (HEADER + "SECRET_BATCH,bad,SECRET_SAMPLE,3,4\n", "timestamp"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,inf,4\n", "feature"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,,4\n", "feature"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,3,4\n", "at least two"),
        (HEADER + "SECRET_BATCH,1,SECRET_SAMPLE,3,4\nB,2,another,3,5\n", "constant feature"),
    ],
)
def test_bad_data_has_private_diagnostics_and_creates_no_output(sandbox, contents, message):
    source, output = sandbox / "prepared.csv", sandbox / "pca.json"
    source.write_bytes(contents if isinstance(contents, bytes) else contents.encode("utf-8"))
    result = analysis(sandbox, source, output, "linear", "--features", "x")
    assert result.returncode != 0
    assert message in result.stderr, result.stderr
    assert "SECRET_BATCH" not in result.stderr and "SECRET_SAMPLE" not in result.stderr
    assert "Traceback" not in result.stderr
    assert result.stdout == ""
    assert not output.exists()


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ([], "--features"),
        (["--features", "x", "--features", "x"], "duplicate feature"),
        (["--features", "time"], "overlap"),
        (["--features", "x", "--sample-column", "batch_id"], "distinct"),
    ],
)
def test_rejects_ambiguous_column_selection(sandbox, options, message):
    source, output = sandbox / "prepared.csv", sandbox / "pca.json"
    source.write_text(DATA, encoding="utf-8")
    result = analysis(sandbox, source, output, "linear", *options)
    assert result.returncode != 0
    assert message in result.stderr, result.stderr
    assert not output.exists()


def test_output_creation_is_exclusive_after_validation(sandbox):
    source, output = sandbox / "prepared.csv", sandbox / "pca.json"
    source.write_text(DATA, encoding="utf-8")
    dangling = sandbox / "dangling.json"
    missing = sandbox / "missing.json"
    dangling.symlink_to(missing)
    live = sandbox / "link.json"
    live.symlink_to(source)
    hard = sandbox / "hard.json"
    os.link(source, hard)
    directory = sandbox / "directory.json"
    directory.mkdir()

    def run(target):
        return analysis(sandbox, source, target, "linear", "--features", "x")

    require_success(run(output))
    original_report = output.read_bytes()
    for target in (output, source, hard, live, dangling, directory):
        result = run(target)
        assert result.returncode != 0
        assert "output already exists" in result.stderr, result.stderr
    assert output.read_bytes() == original_report
    assert source.read_text(encoding="utf-8") == DATA
    assert hard.read_text(encoding="utf-8") == DATA
    assert live.is_symlink() and dangling.is_symlink() and not missing.exists()
    assert directory.is_dir()

    source.write_text(HEADER + "B,2,private-id,nope,2\n", encoding="utf-8")
    result = run(output)
    assert result.returncode != 0
    assert "feature" in result.stderr
    assert "private-id" not in result.stderr
    assert output.read_bytes() == original_report


def test_standardization_at_float_extremes(sandbox):
    source, output = sandbox / "extremes.csv", sandbox / "pca.json"
    source.write_text(HEADER + "B,0,k1,-1.7e308,5e-324\nB,0,k2,1.7e308,1e-323\n", encoding="utf-8")
    require_success(
        analysis(sandbox, source, output, "linear", "--features", "x", "--features", "y")
    )
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["explained_variance_ratio"] == pytest.approx([1.0])
    assert sorted(row["components"][0] for row in report["scores"]) == pytest.approx([-1, 1])


def test_demo_is_deterministic_planted_and_writes_no_files(sandbox):
    first = cli(sandbox, "demo")
    second = cli(sandbox, "demo")
    require_success(first)
    require_success(second)
    assert first.stdout == second.stdout
    report = json.loads(first.stdout)
    assert report["variant"] == "linear"
    assert report["dimensions"] == {"observations": 4, "features": 3, "components": 3}
    assert report["explained_variance_ratio"] == pytest.approx([2 / 3, 1 / 3, 0], abs=1e-14)
    assert not list(sandbox.iterdir())
