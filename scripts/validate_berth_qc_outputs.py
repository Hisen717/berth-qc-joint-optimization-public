from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"


QUAY_LENGTH_M = 2350.0
SAFE_GAP_M = 40.0
TOTAL_QC = 28
SCENARIOS = ("7d", "14d")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def to_float(value: str) -> float:
    return float(value)


def span_end(row: dict[str, str]) -> float:
    return to_float(row["berth_start_m"]) + to_float(row["loa_m"]) + SAFE_GAP_M


def intervals_overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return a_start < b_end and b_start < a_end


def validate_group(rows: list[dict[str, str]]) -> list[str]:
    violations: list[str] = []
    if not rows:
        return ["empty schedule group"]

    algorithm = rows[0]["algorithm"]
    for row in rows:
        call_id = row["call_id"]
        berth_start = to_float(row["berth_start_m"])
        berth_end_with_gap = span_end(row)
        qc_count = int(float(row["qc_count"]))
        start_h = to_float(row["start_h"])
        end_h = to_float(row["end_h"])

        if berth_start < -1e-9:
            violations.append(f"{algorithm}/{call_id}: berth_start_m is negative")
        if berth_end_with_gap > QUAY_LENGTH_M + 1e-9:
            violations.append(f"{algorithm}/{call_id}: LOA plus safety gap exceeds quay length")
        if qc_count <= 0:
            violations.append(f"{algorithm}/{call_id}: qc_count must be positive")
        if qc_count > TOTAL_QC:
            violations.append(f"{algorithm}/{call_id}: qc_count exceeds terminal QC capacity")
        if end_h <= start_h:
            violations.append(f"{algorithm}/{call_id}: end_h must be greater than start_h")

    for idx, first in enumerate(rows):
        for second in rows[idx + 1 :]:
            first_start = to_float(first["start_h"])
            first_end = to_float(first["end_h"])
            second_start = to_float(second["start_h"])
            second_end = to_float(second["end_h"])
            if not intervals_overlap(first_start, first_end, second_start, second_end):
                continue
            first_berth_start = to_float(first["berth_start_m"])
            first_berth_end = span_end(first)
            second_berth_start = to_float(second["berth_start_m"])
            second_berth_end = span_end(second)
            if intervals_overlap(first_berth_start, first_berth_end, second_berth_start, second_berth_end):
                violations.append(
                    f"{algorithm}: berth-space conflict between {first['call_id']} and {second['call_id']}"
                )

    horizon = int(math.ceil(max(to_float(row["end_h"]) for row in rows)))
    for hour in range(horizon + 1):
        active_qc = sum(
            int(float(row["qc_count"]))
            for row in rows
            if to_float(row["start_h"]) <= hour < to_float(row["end_h"])
        )
        if active_qc > TOTAL_QC:
            violations.append(f"{algorithm}: active QC {active_qc} exceeds {TOTAL_QC} at hour {hour}")

    return violations


def main() -> int:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    all_ok = True

    for scenario in SCENARIOS:
        schedule_path = OUTPUTS / f"berth_qc_schedule_{scenario}.csv"
        rows = read_csv(schedule_path)
        by_algorithm: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows:
            by_algorithm[row["algorithm"]].append(row)

        lines.append(f"[{scenario}] {schedule_path.name}")
        for algorithm in sorted(by_algorithm):
            violations = validate_group(by_algorithm[algorithm])
            if violations:
                all_ok = False
                lines.append(f"[{scenario}/{algorithm}] VIOLATIONS")
                lines.extend(f"- {item}" for item in violations)
            else:
                max_hour = max(to_float(row["end_h"]) for row in by_algorithm[algorithm])
                vessel_count = len(by_algorithm[algorithm])
                lines.append(f"[{scenario}/{algorithm}] OK | vessels={vessel_count} | horizon_h={max_hour:.1f}")
        lines.append("")

    validation_path = OUTPUTS / "berth_qc_validation.txt"
    validation_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(validation_path)
    print("OK" if all_ok else "VIOLATIONS")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
