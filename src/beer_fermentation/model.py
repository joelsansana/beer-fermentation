"""Input validation on decoded records, independent of CSV and the CLI."""

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


class AnalysisError(ValueError):
    """A user-facing analysis error whose message contains no input values."""


@dataclass(frozen=True, slots=True)
class Columns:
    features: tuple[str, ...]
    batch: str = "batch_id"
    time: str = "time"
    sample: str = "sample_id"

    def indices(self, header: Sequence[str]) -> tuple[int, ...]:
        if not header:
            raise AnalysisError("missing CSV header")
        if any(not name or name != name.strip() or not name.isprintable() for name in header):
            raise AnalysisError("header names must be nonempty, printable and unpadded")
        lookup = {name: index for index, name in enumerate(header)}
        if len(lookup) != len(header):
            raise AnalysisError("duplicate header column")
        roles = (self.batch, self.time, self.sample)
        if len(set(roles)) != len(roles):
            raise AnalysisError("batch, time and sample columns must be distinct")
        if not self.features:
            raise AnalysisError("select at least one feature column")
        if len(set(self.features)) != len(self.features):
            raise AnalysisError("duplicate feature selection")
        if set(roles).intersection(self.features):
            raise AnalysisError("feature columns must not overlap key columns")
        try:
            return tuple(lookup[name] for name in (*roles, *self.features))
        except KeyError:
            raise AnalysisError("missing required column for a key or selected feature") from None


@dataclass(frozen=True, slots=True)
class Observation:
    batch_id: str
    time: str
    sample_id: str
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Table:
    features: tuple[str, ...]
    observations: tuple[Observation, ...]


def _finite_number(text: str, message: str) -> float:
    text = text.strip()
    if _NUMBER.fullmatch(text):
        value = float(text)
        if math.isfinite(value):
            return value
    raise AnalysisError(message)


def validate_table(
    records: Iterable[Sequence[str]], columns: Columns, *, allow_missing: bool = False
) -> Table:
    rows = iter(records)
    header = next(rows, ())
    batch, time, sample, *features = columns.indices(header)
    seen_samples: set[str] = set()
    observations: list[Observation] = []
    for number, row in enumerate(rows, start=2):
        where = f"CSV record {number}"
        if len(row) != len(header):
            raise AnalysisError(f"{where}: row width does not match header width")
        if not row[batch].strip():
            raise AnalysisError(f"{where}: batch ID is empty")
        if not row[sample].strip():
            raise AnalysisError(f"{where}: sample ID is empty")
        if row[sample] in seen_samples:
            raise AnalysisError(f"{where}: duplicate sample ID")
        _finite_number(row[time], f"{where}: timestamp must be finite numeric")
        values = tuple(
            float("nan")
            if allow_missing and not row[index].strip()
            else _finite_number(
                row[index], f"{where}: feature at column {index + 1} must be finite numeric"
            )
            for index in features
        )
        observations.append(Observation(row[batch], row[time], row[sample], values))
        seen_samples.add(row[sample])
    if len(observations) < 2:
        raise AnalysisError("PCA requires at least two observations")
    return Table(columns.features, tuple(observations))
