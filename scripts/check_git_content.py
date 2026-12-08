"""Check staged paths and blobs, not working files or ignore rules."""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import PurePosixPath

MAX_BYTES = 512 * 1024
TEXT_SUFFIXES = {".py", ".md", ".toml"}
TEXT_ROOT_FILES = {".gitignore", "uv.lock"}
REVIEWED_ASSETS = {
    b"data/synthetic/fermentation.csv": (
        "fc42ba76507255ecca7d567fecd15cd4b7033a17d07ae2c6f504820aad00c2f1"
    ),
    b"docs/figures/fermentation-case.svg": (
        "ba588b72babe30c7abc1bb20f2b431305bf97de4234651f94f18436f1e888515"
    ),
}
BLOCKED_PARTS = set(
    "data datasets inputs outputs reports notebooks spreadsheets presentations"
    " scratch .scratch .venv build dist __pycache__ .pytest_cache .ruff_cache".split()
)
BLOCKED_SUFFIXES = set(
    ".csv .tsv .json .jsonl .ndjson .parquet .feather .arrow .npy .npz .h5 .hdf5"
    " .mat .jmp .db .sqlite .sqlite3 .ipynb .xls .xlsx .xlsm .xlsb .ods"
    " .ppt .pptx .pptm .odp .pdf .zip .gz .7z .bin .png .jpg .jpeg .svg".split()
)


class GuardError(Exception):
    pass


def _git(*args: str, stdin: bytes | None = None) -> bytes:
    try:
        result = subprocess.run(
            ["git", "--no-pager", "--no-replace-objects", "-c", "core.fsmonitor=false", *args],
            input=stdin,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        raise GuardError(f"could not run Git {args[0]}") from None
    return result.stdout


def _allowed_path(raw: bytes) -> bool:
    try:
        path = PurePosixPath(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return False
    if not str(path).isprintable():
        return False
    if any(
        part.casefold() in BLOCKED_PARTS
        or BLOCKED_SUFFIXES.intersection(PurePosixPath(part.casefold()).suffixes)
        for part in path.parts
    ):
        return False
    return str(path) in TEXT_ROOT_FILES or path.suffix.casefold() in TEXT_SUFFIXES


def _plain_text(blob: bytes) -> bool:
    try:
        text = blob.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return all(char in "\r\n\t" or not (ord(char) < 32 or 127 <= ord(char) <= 159) for char in text)


def _staged_violations() -> tuple[int, list[str]]:
    if _git("rev-parse", "--show-prefix") != b"\n":
        raise GuardError("run from the root of the Git worktree")
    paths = _git(
        "diff",
        "--cached",
        "--name-only",
        "-z",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--diff-filter=d",
        "--",
    ).split(b"\x00")[:-1]
    index = {}
    for entry in _git("ls-files", "--stage", "-z").split(b"\x00")[:-1]:
        metadata, raw_path = entry.split(b"\t", 1)
        mode, oid, stage = metadata.split()
        index.setdefault(raw_path, []).append((mode, oid, stage))

    violations = []
    for raw_path in dict.fromkeys(paths):
        name = repr(os.fsdecode(raw_path))
        entries = index.get(raw_path, [])
        if len(entries) != 1 or entries[0][2] != b"0":
            violations.append(f"{name}: no single resolved index entry")
            continue
        mode, oid, _ = entries[0]
        if mode not in (b"100644", b"100755"):
            violations.append(f"{name}: non-regular staged path (symlink or other special mode)")
            continue
        approved_hash = REVIEWED_ASSETS.get(raw_path)
        if approved_hash is None and not _allowed_path(raw_path):
            violations.append(
                f"{name}: blocked path (only project source and documentation allowed)"
            )
            continue
        info = _git("cat-file", "--batch-check=%(objecttype) %(objectsize)", stdin=oid + b"\n")
        kind, _, size = info.strip().partition(b" ")
        if kind != b"blob" or not size.isdigit():
            violations.append(f"{name}: cannot verify staged blob type or size")
        elif int(size) > MAX_BYTES:
            violations.append(f"{name}: staged blob exceeds 512 KiB ({int(size)} bytes)")
        else:
            blob = _git("cat-file", "blob", oid.decode("ascii"))
            if not _plain_text(blob):
                violations.append(f"{name}: staged blob is not UTF-8 text")
            elif approved_hash is not None and hashlib.sha256(blob).hexdigest() != approved_hash:
                violations.append(f"{name}: does not match the reviewed synthetic asset")
    return len(set(paths)), violations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--staged", action="store_true", required=True)
    parser.parse_args()
    try:
        count, violations = _staged_violations()
    except GuardError as error:
        print(f"check_git_content: {error}", file=sys.stderr)
        return 2
    if violations:
        for violation in violations:
            print(f"check_git_content: {violation}", file=sys.stderr)
        return 1
    print(f"check_git_content: OK ({count} staged path(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
