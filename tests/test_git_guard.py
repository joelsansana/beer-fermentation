import os
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "scripts" / "check_git_content.py"
FIXTURE = Path(__file__).resolve().parents[1] / "data/synthetic/fermentation.csv"
FIGURE = Path(__file__).resolve().parents[1] / "docs/figures/fermentation-case.svg"
LIMIT = 512 * 1024


@pytest.fixture
def disposable_git(sandbox):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0")

    def run(*command):
        return subprocess.run(
            command, cwd=sandbox, env=env, capture_output=True, text=True, check=False
        )

    def git(*args):
        result = run("git", *args)
        assert result.returncode == 0, result.stderr
        return result.stdout

    def guard():
        return run(sys.executable, "-B", str(GUARD), "--staged")

    git("init", "--quiet", "--template=", "--initial-branch=main")
    return git, guard


def test_force_staged_ignored_dummy_is_rejected_then_removal_passes(sandbox, disposable_git):
    git, guard = disposable_git
    (sandbox / ".gitignore").write_text("*.csv\n", encoding="utf-8")
    dummy = sandbox / "invented-dummy.csv"
    dummy.write_text("invented,value\na,1\n", encoding="utf-8")
    git("check-ignore", dummy.name)
    git("add", "--", ".gitignore")
    baseline = guard()
    assert baseline.returncode == 0, baseline.stderr
    git("add", "-f", "--", dummy.name)
    refused = guard()
    print(f"force-staged CSV: exit {refused.returncode}; {refused.stderr.strip()}")
    assert refused.returncode == 1
    assert repr(dummy.name) in refused.stderr and "blocked path" in refused.stderr
    git("rm", "--cached", "--", dummy.name)
    assert dummy.exists()
    removed = guard()
    print(f"after index removal: exit {removed.returncode}; {removed.stdout.strip()}")
    assert removed.returncode == 0, removed.stderr


@pytest.mark.parametrize(
    "name",
    ["pilot.IPYNB", "table.XLSX", "talk.pptx", "backup.bin", "data/note.md", "series.csv.py"],
)
def test_blocks_disallowed_paths_regardless_of_contents(sandbox, disposable_git, name):
    git, guard = disposable_git
    path = sandbox / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("harmless invented text\n", encoding="utf-8")
    git("add", "--", name)
    result = guard()
    assert result.returncode == 1
    assert "blocked path" in result.stderr and repr(name) in result.stderr


def test_rejects_staged_symlink_and_binary_under_text_name(sandbox, disposable_git):
    git, guard = disposable_git
    (sandbox / "link.py").symlink_to("missing-local-target")
    (sandbox / "binary.py").write_bytes(b"abc\x00def\n")
    (sandbox / "non-utf8.py").write_bytes(b"\xff\xfe\xff")
    git("add", "--", "link.py", "binary.py", "non-utf8.py")
    (sandbox / "link.py").unlink()
    (sandbox / "link.py").write_text("# regular now (unstaged)\n", encoding="utf-8")
    (sandbox / "binary.py").write_text("# text now (unstaged)\n", encoding="utf-8")
    result = guard()
    assert result.returncode == 1
    assert "'link.py'" in result.stderr and "symlink" in result.stderr
    for name in ("binary.py", "non-utf8.py"):
        assert repr(name) in result.stderr
    assert result.stderr.count("not UTF-8 text") == 2


def test_size_limit_uses_index_not_worktree(sandbox, disposable_git):
    git, guard = disposable_git
    boundary = sandbox / "boundary.md"
    boundary.write_bytes(b"x" * (LIMIT - 1) + b"\n")
    git("add", "--", boundary.name)
    boundary.write_bytes(b"x" * LIMIT + b"\n")
    result = guard()
    assert result.returncode == 0, result.stderr
    git("add", "--", boundary.name)
    boundary.write_text("small unstaged replacement\n", encoding="utf-8")
    result = guard()
    assert result.returncode == 1
    assert repr(boundary.name) in result.stderr and "exceeds 512 KiB" in result.stderr


def test_guard_handles_newline_in_staged_path(sandbox, disposable_git):
    git, guard = disposable_git
    name = "invented\nname.csv"
    (sandbox / name).write_text("invented,data\n", encoding="utf-8")
    git("add", "--", name)
    result = guard()
    assert result.returncode == 1
    assert repr(name) in result.stderr


@pytest.mark.parametrize("asset", [FIXTURE, FIGURE], ids=["csv", "svg"])
def test_only_the_reviewed_asset_bytes_are_allowed(sandbox, disposable_git, asset):
    git, guard = disposable_git
    name = asset.relative_to(GUARD.parents[1]).as_posix()
    actual = sandbox / name
    actual.parent.mkdir(parents=True)
    actual.write_bytes(asset.read_bytes())
    git("add", "--", name)
    assert guard().returncode == 0
    actual.write_text("invented,replacement\n1,2\n")
    git("add", "--", name)
    assert guard().returncode == 1
