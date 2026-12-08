"""Render the front-page figure from the synthetic case; no input files or network."""

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

from beer_fermentation.batch_case import END_HOUR, assess, reference_profile, synthetic_cases

INK, MUTED = "#102b3a", "#455e69"
SLOW, LOW, REF = "#086786", "#ac4826", "#496854"


def chart() -> str:
    refs, slow, low = synthetic_cases()
    profile = reference_profile(refs)
    early = assess(slow, profile, as_of=48)
    same_review = early.review_hour
    assert same_review == 48 and same_review == assess(low, profile, as_of=48).review_hour
    left, top, width, height = 88, 174, 552, 269

    def x(h: int) -> float:
        return left + h * width / END_HOUR

    def y(g_l: float) -> float:
        return top + height * (1 - g_l / 80)

    def xy(h: int, v: float) -> str:
        return f"{x(h):.2f},{y(v):.2f}"

    parts = [
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 536"
    role="img" aria-labelledby="title desc">
<title id="title">Two batches run slow, but only one falls short at the endpoint</title>
<desc id="desc">Invented data. Both candidates trigger a review at 48 hours.
The slow run reaches the example targets by 168 hours; the lower conversion run does not.</desc>
<rect width="1000" height="536" rx="20" fill="#f2f6f7"/>
<rect x="28" y="119" width="630" height="368" rx="14" fill="#fff"/>
<rect x="675" y="119" width="297" height="368" rx="14" fill="#fff"/>
<g font-family="DejaVu Sans, Arial, sans-serif">"""
    ]

    def text(
        a: float,
        b: float,
        label: str,
        size: int = 15,
        *,
        color: str = INK,
        bold: bool = False,
        anchor: str = "start",
    ) -> None:
        weight = 700 if bold else 400
        parts.append(
            f'<text x="{a:.2f}" y="{b:.2f}" fill="{color}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(label)}</text>'
        )

    def line(
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        color: str,
        size: float = 1,
        dash: str = "none",
    ) -> None:
        parts.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{color}" stroke-width="{size}" stroke-dasharray="{dash}"/>'
        )

    text(32, 35, "FERMENTATION  /  SYNTHETIC CASE STUDY", 14, color=SLOW, bold=True)
    text(31, 76, "Behind schedule or below target?", 35, bold=True)
    text(
        32,
        101,
        "The same early warning can lead to different decisions at the endpoint.",
        16,
        color=MUTED,
    )
    text(46, 147, "Fermentable sugar consumed  ·  g/L", 17, bold=True)
    for value in (0, 20, 40, 60, 80):
        line(x(0), y(value), x(END_HOUR), y(value), color="#dae3e7")
        text(x(0) - 13, y(value) + 5, str(value), 13, color=MUTED, anchor="end")
    for point in profile:
        text(x(point.hour), 463, str(point.hour), 13, color=MUTED, anchor="middle")
    text(366, 481, "Hours since batch start", 13, color=MUTED, anchor="middle")
    polygon = " ".join(
        [xy(p.hour, p.high) for p in profile] + [xy(p.hour, p.low) for p in reversed(profile)]
    )
    parts.append(
        f'<polygon points="{polygon}" fill="#cfe1d5" stroke="{REF}" '
        'stroke-width="1" stroke-opacity=".6"/>'
    )
    line(x(same_review), y(0), x(same_review), y(80), color=MUTED, dash="5 4")
    text(x(same_review) + 8, 427, "Review at 48 h", 13, color=MUTED, bold=True)

    for run, color, dash in ((slow, SLOW, "none"), (low, LOW, "8 5")):
        points = [(p.hour, run[0].sugar_g_l - p.sugar_g_l) for p in run]
        mark = " ".join(xy(h, v) for h, v in points)
        parts.append(
            f'<polyline points="{mark}" fill="none" stroke="{color}" '
            f'stroke-width="3" stroke-dasharray="{dash}"/>'
        )
        for h, v in points:
            parts.append(f'<circle cx="{x(h):.2f}" cy="{y(v):.2f}" r="3" fill="{color}"/>')

    text(695, 148, "Endpoint checks  ·  168 h", 17, bold=True)
    line(695, 166, 952, 166, color="#dae3e7")
    for label, run, color, dash, v in (
        ("Slow, meets screen", slow, SLOW, "none", 200),
        ("Endpoint shortfall", low, LOW, "8 5", 314),
    ):
        endpoint = assess(run, profile, as_of=END_HOUR).endpoint
        assert endpoint is not None and endpoint.yield_g_g is not None
        line(695, v - 5, 721, v - 5, color=color, size=3, dash=dash)
        text(733, v, label, 16, color=color, bold=True)
        text(695, v + 24, f"{endpoint.consumed_g_l:.1f} g/L sugar consumed", 15)
        text(695, v + 47, f"{endpoint.yield_g_g:.2f} g/g apparent ethanol yield", 15)
        text(695, v + 69, f"{endpoint.marker_mg_l:.3f} mg/L diacetyl marker", 14, color=MUTED)
    parts.append('<rect x="695" y="419" width="24" height="12" fill="#cfe1d5"/>')
    text(728, 430, "Range from six reference batches", 13, color=MUTED)
    text(695, 453, "Illustrative screen, not release criteria.", 13, color=MUTED)
    text(
        32,
        514,
        "Invented trajectories and thresholds. Points are scheduled readings; "
        "lines are visual guides.",
        13,
        color=MUTED,
    )
    return "\n".join([*parts, "</g>", "</svg>", ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new SVG path")
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(chart())


if __name__ == "__main__":
    main()
