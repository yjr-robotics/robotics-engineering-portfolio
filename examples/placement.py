"""Compare a static RGB-D observation with two nested placement windows.

All defaults are synthetic. This module has no robot interface. Each row groups
observations at one placement. A placement hint never triggers any motion.
"""
import argparse
import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple, Tuple

AXES = ("dx_mm", "dy_mm", "dz_mm", "du_px", "dv_px")
COLUMNS = ("pose", "frames", "min_depth_mm", "max_depth_mm") + AXES
SAMPLE = Path(__file__).with_name("synthetic_placements.csv")


def axes(values):
    numbers = tuple(float(x) for x in values)
    if len(numbers) != 5 or not all(math.isfinite(x) for x in numbers):
        raise ValueError("expected five finite offsets in mm, mm, mm, px, px")
    return numbers


@dataclass(frozen=True)
class Windows:
    inner: Tuple[float, ...]
    outer: Tuple[float, ...]

    def __post_init__(self):
        object.__setattr__(self, 'inner', axes(self.inner))
        object.__setattr__(self, 'outer', axes(self.outer))
        for a, b in zip(self.inner, self.outer):
            if not 0 < a < b:
                raise ValueError("each inner limit must be positive and below the outer limit")


DEMO = Windows((10, 15, 25, 8, 8), (30, 40, 75, 30, 30))


class Hint(NamedTuple):
    label: str
    outside: Tuple[str, ...]


def classify(offset, windows=DEMO):
    """Both box boundaries are inclusive. Report why the decisive test failed."""
    absolute = tuple(abs(x) for x in axes(offset))
    for limits, label in ((windows.outer, "REPOSITION"), (windows.inner, "ADJUST")):
        failed = tuple(axis for axis, value, limit in zip(AXES, absolute, limits)
                       if value > limit)
        if failed:
            return Hint(label, failed)
    return Hint("IN_WINDOW", ())


def evaluate(path, windows=DEMO):
    """Validate a whole file before printing any results."""
    rows, seen = [], set()
    with Path(path).open(encoding="utf-8", newline="") as stream:
        it = csv.reader(stream)
        if tuple(next(it, ())) != COLUMNS:
            raise ValueError("unexpected header, check axis order and units")
        for num, row in enumerate(it, 2):
            if len(row) != len(COLUMNS):
                raise ValueError("row %d has missing or extra fields" % num)
            name, count, lo, hi, *delta = row
            name, count, lo, hi = name.strip(), int(count), float(lo), float(hi)
            if not name or name in seen or count < 1:
                raise ValueError("row %d has an invalid or duplicate group" % num)
            if not (0 < lo <= hi and math.isfinite(hi)):
                raise ValueError("row %d has an invalid depth range" % num)
            seen.add(name)
            rows.append((name, count, hi - lo, classify(delta, windows)))
    if not rows:
        raise ValueError("no observations")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", default=SAMPLE)
    parser.add_argument("--inner", type=float, nargs=5)
    parser.add_argument("--outer", type=float, nargs=5)
    args = parser.parse_args()
    try:
        if bool(args.inner) != bool(args.outer):
            raise ValueError("provide both windows or neither")
        custom = args.csv.resolve() != SAMPLE.resolve()
        if custom and not args.inner:
            raise ValueError("custom CSV requires explicit --inner and --outer limits")
        windows = Windows(tuple(args.inner), tuple(args.outer)) if args.inner else DEMO
        results = evaluate(args.csv, windows)
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))
    print("user CSV" if custom else "synthetic data", "| placement hints only")
    for name, count, spread, answer in results:
        print(f"{name:8} {count:>2} frames  {spread:>4g} mm  {answer.label:12}",
              ", ".join(answer.outside) or "-")
    print(f"{len(results)} groups, {sum(r[1] for r in results)} observations")


if __name__ == "__main__":
    main()
