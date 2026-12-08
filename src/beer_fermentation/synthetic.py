"""Invented profiles: declining endpoint conversion and yield, rising late flavour marker.

No archive samples, fitting, or estimated case parameters enter the generator.
"""

import csv
import io
import math

FEATURES = ("sugar_g_l", "ethanol_g_l", "diacetyl_mg_l", "volatiles_au", "extract_au")


def synthetic_csv() -> str:
    """Build eight invented batches on nine uneven times with independent replicate keys."""
    file = io.StringIO(newline="")
    out = csv.writer(file, lineterminator="\n")
    out.writerow(("batch_id", "time", "sample_id", *FEATURES))
    for b in range(1, 9):
        for i, day in enumerate((0, 0.5, 1, 1.5, 2.5, 3.5, 5, 6, 8)):
            for replicate in (1, 2):
                change = 0.5 * (2 * replicate - 3)
                fraction = 1 - math.exp(-day * (0.85 - 0.035 * b))
                consumed = (78 - 2 * b) * fraction
                row = [
                    95 + 0.3 * b - consumed + change * 0.24,
                    1.2 + (0.48 - 0.012 * b) * consumed + change * 0.1,
                    0.04
                    + (0.31 + 0.018 * b) * day * math.exp(-0.9 * day)
                    + 0.065 * (b / 8) * fraction
                    + change * 0.008,
                    2.8 + 0.37 * b + 3.2 * fraction + 0.18 * math.sin(day + b) + change * 0.15,
                    16 - 0.11 * consumed + 0.08 * b + change * 0.3,
                ]
                fields = [f"{v:.6f}" for v in row]
                if (b + i + replicate) % 8 == 0 and 0 < i < 8:
                    fields[(b + 3 * i) % len(row)] = ""
                if (b, i, replicate) == (4, 8, 1):
                    fields[1] = ""  # Deliberately absent endpoint measurement, not a zero.
                out.writerow((f"demo-{b:02}", day, f"demo-{b:02}-{i:02}-{replicate}", *fields))
    return file.getvalue()
