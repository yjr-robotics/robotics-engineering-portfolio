"""Synthetic 2-D exercise. One infinite wall, no yaw, no sensor or robot I/O.

The normal points from a point mass toward the wall. A positive projection
closes the gap. The examples assume the obstacle has already been selected.
These illustrative settings are unsuitable for deployment.
"""
import argparse
import math
from dataclasses import dataclass
from typing import NamedTuple, Tuple

Vector = Tuple[float, float]


@dataclass(frozen=True)
class Limits:
    stop_m: float = 0.10
    slow_m: float = 0.30
    short_s: float = 0.25
    band: float = 1.05

    def __post_init__(self):
        nums = (self.stop_m, self.slow_m, self.short_s, self.band)
        if (not all(math.isfinite(x) for x in nums) or self.band < 1
                or not 0 < self.stop_m * self.band < self.slow_m or self.short_s <= 0):
            raise ValueError("check gap limits, band and time threshold")


class Result(NamedTuple):
    mode: str
    output: Vector
    ttc_s: float


def project(velocity, normal, gap_m, limits=Limits()):
    """Decompose into the wall basis and scale only the approaching component.

    In either stop case this example cancels the whole translation.
    """
    vx, vy = velocity
    nx, ny = normal
    if not all(math.isfinite(v) for v in (vx, vy, nx, ny, gap_m)) or gap_m < 0:
        raise ValueError("finite numbers and nonnegative gap required")
    length = math.hypot(nx, ny)
    if not 0 < length < math.inf:
        raise ValueError("nonzero finite wall normal required")
    nx, ny = nx / length, ny / length
    toward = vx * nx + vy * ny
    if toward <= 0:
        return Result("CLEAR", (vx, vy), math.inf)
    ttc = gap_m / toward
    if gap_m <= limits.stop_m:
        return Result("GAP_STOP", (0.0, 0.0), ttc)
    if gap_m <= limits.band * limits.stop_m and ttc <= limits.short_s:
        return Result("NEAR_TTC_STOP", (0.0, 0.0), ttc)
    if gap_m >= limits.slow_m:
        return Result("CLEAR", (vx, vy), ttc)
    fraction = (gap_m - limits.stop_m) / (limits.slow_m - limits.stop_m)
    across = toward * fraction
    along = -vx * ny + vy * nx
    return Result("SLOW", (across * nx - along * ny, across * ny + along * nx), ttc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", nargs=5, type=float, metavar=("VX", "VY", "NX", "NY", "GAP"))
    args = parser.parse_args()
    cases = [args.case] if args.case else [
        (0.40, 0.30, 1, 0, 0.200),  # ramp midpoint
        (0.80, 0.30, 1, 0, 0.160),  # short TTC, outside the narrow band
        (0.52, 0.30, 1, 0, 0.104),  # same TTC, inside the band
        (-0.10, 0.30, 1, 0, 0.090),  # moving away
    ]
    print("synthetic single-wall model | m, s, m/s")
    for vx, vy, nx, ny, gap in cases:
        try:
            mode, (ux, uy), ttc = project((vx, vy), (nx, ny), gap)
        except ValueError as error:
            parser.error(str(error))
        print(f"{mode:14} gap {gap:.3f}  TTC {ttc:.2f}  "
              f"({vx:.3f}, {vy:.3f}) -> ({ux:.3f}, {uy:.3f})")


if __name__ == "__main__":
    main()
