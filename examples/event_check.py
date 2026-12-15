"""逐次检查示例中的问答与导航事件顺序。输入为专门构造的符号事件。"""

import argparse
import csv
from pathlib import Path


EXPECTED = {
    "voice": ("prompt", "recognized", "answer", "spoken"),
    "navigation": ("goal", "arrived", "announced"),
}


def read_cases(path):
    cases = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["scenario", "run", "event"]:
            raise ValueError("CSV 表头应为 scenario,run,event")
        for line, row in enumerate(reader, start=2):
            scenario, run, event = (row[key] for key in reader.fieldnames)
            if scenario not in EXPECTED or not run or not event:
                raise ValueError(f"第 {line} 行的场景、运行标记或事件无效")
            cases.setdefault((scenario, run), []).append(event)
    if not cases:
        raise ValueError("CSV 没有事件")
    return cases


def check(expected, actual):
    for index, wanted in enumerate(expected):
        if index >= len(actual):
            return f"记录提前结束，缺少 {wanted}"
        if actual[index] != wanted:
            return f"第 {index + 1} 步期望 {wanted}，实际为 {actual[index]}"
    if len(actual) > len(expected):
        return f"流程结束后出现额外事件 {actual[len(expected)]}"
    return "顺序完整"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, nargs="?",
                        default=Path(__file__).with_name("synthetic_events.csv"))
    args = parser.parse_args()
    try:
        cases = read_cases(args.csv_path)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    for (scenario, run), events in cases.items():
        print(f"{scenario}/{run}  {check(EXPECTED[scenario], events)}")


if __name__ == "__main__":
    main()
