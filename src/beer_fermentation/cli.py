"""Local command-line entry point; no data is sent over the network."""

import argparse
import csv
import io
import json
import sys
from pathlib import Path

import numpy as np

from .csv_input import load_csv, read_records
from .model import AnalysisError, Columns, validate_table
from .report import VARIANTS, build_report, demo_report
from .synthetic import synthetic_csv


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="beer_fermentation", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    tables = {}
    for name, help_text in (
        ("analyze", "PCA on one prepared CSV"),
        ("prepare", "fill blank measurements using linear or Python TSR"),
        ("fpca", "Python functional PCA alternative to JMP"),
        ("pls", "PLS and VIP for elapsed-day prediction"),
    ):
        cmd = tables[name] = commands.add_parser(name, help=help_text, allow_abbrev=False)
        cmd.add_argument("input", type=Path, metavar="INPUT")
        cmd.add_argument("--output", type=Path, required=True, metavar="OUTPUT")
        cmd.add_argument(
            "--features",
            action="append",
            required=True,
            metavar="NAME",
            help="repeat once per selected measurement, in desired order",
        )
        cmd.add_argument("--batch-column", default="batch_id", metavar="NAME")
        cmd.add_argument("--time-column", default="time", metavar="NAME")
        cmd.add_argument("--sample-column", default="sample_id", metavar="NAME")
    tables["analyze"].add_argument(
        "--variant", choices=VARIANTS, required=True, help="input provenance only"
    )
    tables["prepare"].add_argument("--method", choices=("linear", "tsr-python"), required=True)
    tables["prepare"].add_argument("--rank", type=int, default=2, help="TSR rank")
    tables["fpca"].add_argument("--components", type=int, default=3)
    tables["fpca"].add_argument("--smoothing", type=float, default=0.001)
    tables["fpca"].add_argument("--grid-size", type=int, default=101)
    tables["pls"].add_argument("--day-column", help="elapsed-day header (default: time column)")
    tables["pls"].add_argument("--components", type=int, default=2, help="fixed grouped rank")
    tables["pls"].add_argument("--historical-scaling", choices=("batch-aligned", "observation"))
    tables["pls"].add_argument(
        "--candidate",
        action="append",
        type=int,
        help="repeat for historical CV component grid; required in that mode",
    )
    tables["pls"].add_argument("--splits", type=int, default=30, help="historical CV splits")
    commands.add_parser("demo", help="print a small invented PCA report", allow_abbrev=False)
    synth = commands.add_parser("generate", help="write the invented CSV", allow_abbrev=False)
    synth.add_argument("--output", type=Path, required=True)
    return parser


def _render(report: dict) -> str:
    try:
        return json.dumps(report, indent=2, allow_nan=False) + "\n"
    except ValueError:
        raise AnalysisError("analysis output exceeded numeric range") from None


def _write_output(path: Path, payload: str) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(payload)
    except FileExistsError:
        raise AnalysisError("output already exists; choose an unused report path") from None
    except OSError:
        raise AnalysisError("could not create or write output report") from None


def _workflow(args: argparse.Namespace, columns: Columns) -> str:
    records = list(read_records(args.input))
    table = validate_table(records, columns, allow_missing=args.command in ("prepare", "fpca"))
    values = np.asarray([o.values for o in table.observations])
    batch = [o.batch_id for o in table.observations]
    time = [float(o.time) for o in table.observations]
    if args.command == "prepare":
        from .impute import linear, trimmed_scores

        if args.method == "linear":
            filled = linear(values, batch, time)
        else:
            result = trimmed_scores(values, rank=args.rank)
            if not result.converged:
                raise AnalysisError("Python TSR alternative did not converge; no CSV written")
            filled = result.values
        selected = columns.indices(records[0])[3:]
        for i, j in zip(*np.where(np.isnan(values) & np.isfinite(filled)), strict=True):
            records[i + 1][selected[j]] = repr(float(filled[i, j]))
        buf = io.StringIO(newline="")
        csv.writer(buf, lineterminator="\r\n").writerows(records)
        return buf.getvalue()
    if args.command == "fpca":
        from .functional import fit_fpca

        variables = {}
        for name, signal in zip(columns.features, values.T, strict=True):
            fit = fit_fpca(
                signal,
                batch,
                time,
                n_components=args.components,
                grid_size=args.grid_size,
                smoothing=args.smoothing,
            )
            variables[name] = {
                "batch_ids": fit.batch_ids,
                "time_grid": fit.grid.tolist(),
                "mean_curve": fit.mean.tolist(),
                "fitted_curves": fit.curves.tolist(),
                "eigenfunctions": fit.eigenfunctions.tolist(),
                "scores": fit.scores.tolist(),
                "explained_variance_ratio": fit.variance_ratio.tolist(),
                "summaries": fit.summaries,
            }
        return _render(
            {
                "method": "python-spline-fpca-alternative-not-jmp",
                "smoothing": args.smoothing,
                "variables": variables,
            }
        )

    from .pls import grouped_day, historical_day

    day = time
    if args.day_column and args.day_column != columns.time:
        day_table = validate_table(
            records, Columns((args.day_column,), columns.batch, columns.time, columns.sample)
        )
        day = [o.values[0] for o in day_table.observations]
    if args.day_column in columns.features:
        raise AnalysisError("elapsed day cannot be a predictor")
    if args.historical_scaling:
        result = historical_day(
            values,
            day,
            batch,
            scaling=args.historical_scaling,
            candidates=tuple(args.candidate or ()),
            n_splits=args.splits,
        )
    else:
        result = grouped_day(values, day, batch, n_components=args.components)
    return _render({**result, "features": table.features})


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "demo":
            sys.stdout.write(_render(demo_report()))
            return 0
        if args.command == "generate":
            payload = synthetic_csv()
        else:
            columns = Columns(
                tuple(args.features), args.batch_column, args.time_column, args.sample_column
            )
            if args.command == "analyze":
                payload = _render(build_report(load_csv(args.input, columns), args.variant))
            else:
                payload = _workflow(args, columns)
        _write_output(args.output, payload)
    except AnalysisError as error:
        print(f"beer_fermentation: {error}", file=sys.stderr)
        return 2
    return 0
