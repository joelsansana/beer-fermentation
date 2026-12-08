"""Read a local UTF-8 CSV without leaking raw parser diagnostics."""

import csv
from collections.abc import Iterable, Iterator
from enum import Enum, auto
from pathlib import Path

from .model import AnalysisError, Columns, Table, validate_table


class _Field(Enum):
    START = auto()
    UNQUOTED = auto()
    QUOTED = auto()
    AFTER_QUOTE = auto()


def _checked_lines(lines: Iterable[str]) -> Iterator[str]:
    # csv.reader(strict=True) still treats a quote in an unquoted field as literal text.
    # Check quoting and NULs here, leaving field decoding and record framing to csv.reader.
    state = _Field.START
    for line in lines:
        for char in line:
            if char == "\x00":
                raise csv.Error("NUL in CSV")
            if char == '"':
                if state is _Field.UNQUOTED:
                    raise csv.Error("quote in an unquoted field")
                state = _Field.AFTER_QUOTE if state is _Field.QUOTED else _Field.QUOTED
            elif state is not _Field.QUOTED:
                if char in ",\r\n":
                    state = _Field.START
                elif state is _Field.AFTER_QUOTE:
                    raise csv.Error("text after a closing quote")
                else:
                    state = _Field.UNQUOTED
        yield line


def read_records(path: Path) -> Iterator[list[str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            yield from csv.reader(_checked_lines(source), strict=True)
    except UnicodeError:
        raise AnalysisError("input CSV must be UTF-8") from None
    except csv.Error:
        raise AnalysisError("malformed CSV quoting, field size or characters") from None
    except OSError:
        raise AnalysisError("could not read input CSV") from None


def load_csv(path: Path, columns: Columns) -> Table:
    return validate_table(read_records(path), columns)
