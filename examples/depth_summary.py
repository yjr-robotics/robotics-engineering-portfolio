"""用合成样例区分组内深度波动和摆位之间的深度差。"""

import argparse
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean


def read_groups(path):
    groups = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["pose", "depth_mm"]:
            raise ValueError("CSV 表头应为 pose,depth_mm")
        for row_number, row in enumerate(reader, start=2):
            pose = (row["pose"] or "").strip()
            try:
                depth = float(row["depth_mm"])
            except (ValueError, TypeError) as error:
                raise ValueError(f"第 {row_number} 行缺少有效的深度数值") from error
            if not pose or not math.isfinite(depth) or depth <= 0:
                raise ValueError(f"第 {row_number} 行需要摆位名和有限正深度")
            groups[pose].append(depth)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, nargs="?",
                        default=Path(__file__).with_name("synthetic_depth.csv"))
    parser.add_argument("--reference", default="reference")
    args = parser.parse_args()
    try:
        groups = read_groups(args.csv_path)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    if args.reference not in groups:
        parser.exit(1, "CSV 中找不到指定的参考摆位\n")

    baseline = mean(groups[args.reference])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["pose", "count", "mean_mm", "range_mm", "delta_from_reference_mm"])
    for pose, samples in groups.items():
        average = mean(samples)
        writer.writerow([pose, len(samples), f"{average:.2f}",
                         f"{max(samples) - min(samples):.2f}", f"{average - baseline:+.2f}"])


if __name__ == "__main__":
    main()
