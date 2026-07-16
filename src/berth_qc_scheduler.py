from __future__ import annotations

import csv
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Iterable


@dataclass(frozen=True)
class TerminalConfig:
    quay_length_m: float = 2350.0
    safe_gap_m: float = 40.0
    space_step_m: float = 50.0
    time_step_h: int = 1
    total_qc: int = 28
    qc_productivity: float = 35.0
    interference_lambda: float = 0.04
    waiting_cost_per_h: float = 150.0
    berth_deviation_cost_per_50m: float = 100.0
    delay_cost_per_h: float = 250.0


@dataclass(frozen=True)
class VesselCall:
    call_id: str
    vessel_name: str
    arrival_h: float
    due_h: float
    loa_m: float
    teu: int
    workload_moves: int
    preferred_pos_m: float
    qc_min: int
    qc_max: int
    terminal_code: str
    schedule_type: str
    data_status: str


@dataclass(frozen=True)
class ScheduleEntry:
    algorithm: str
    call_id: str
    vessel_name: str
    arrival_h: float
    due_h: float
    start_h: float
    end_h: float
    berth_start_m: float
    berth_end_m: float
    loa_m: float
    qc_count: int
    workload_moves: int
    teu: int
    waiting_h: float
    delay_h: float
    berth_deviation_m: float
    objective_component: float
    schedule_type: str


@dataclass(frozen=True)
class DecodeResult:
    entries: tuple[ScheduleEntry, ...]
    objective: float
    feasible: bool
    infeasible_count: int


@dataclass(frozen=True)
class Metrics:
    algorithm: str
    scenario: str
    vessel_count: int
    total_waiting_h: float
    avg_waiting_h: float
    total_delay_h: float
    max_delay_h: float
    makespan_h: float
    total_workload_moves: int
    daily_throughput_moves: float
    qc_utilization: float
    berth_occupancy: float
    objective_value: float
    infeasible_count: int


def read_calls(path: Path) -> list[VesselCall]:
    rows: list[VesselCall] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                VesselCall(
                    call_id=row["call_id"],
                    vessel_name=row["vessel_name"],
                    arrival_h=float(row["arrival_h"]),
                    due_h=float(row["due_h"]),
                    loa_m=float(row["loa_m"]),
                    teu=int(float(row["teu"])),
                    workload_moves=int(float(row["workload_moves"])),
                    preferred_pos_m=float(row["preferred_pos_m"]),
                    qc_min=int(float(row["qc_min"])),
                    qc_max=int(float(row["qc_max"])),
                    terminal_code=row.get("terminal_code", ""),
                    schedule_type=row.get("schedule_type", ""),
                    data_status=row.get("data_status", ""),
                )
            )
    return rows


def write_csv(path: Path, rows: Iterable[dict], fieldnames: list[str] | None = None) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = sorted({key for row in rows for key in row}) if rows else ["empty"]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def duration_h(call: VesselCall, qc_count: int, cfg: TerminalConfig) -> int:
    gamma = max(0.55, 1.0 - cfg.interference_lambda * max(0, qc_count - 1))
    productive_rate = cfg.qc_productivity * qc_count * gamma
    return max(1, int(math.ceil(call.workload_moves / productive_rate)))


def interval_overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return a_start < b_end and b_start < a_end


def spatial_overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return a_start < b_end and b_start < a_end


def qc_usage_at(entries: list[ScheduleEntry], hour: int) -> int:
    used = 0
    for entry in entries:
        if entry.start_h <= hour < entry.end_h:
            used += entry.qc_count
    return used


def candidate_positions(call: VesselCall, cfg: TerminalConfig) -> list[float]:
    vessel_span = call.loa_m + cfg.safe_gap_m
    max_pos = max(0.0, cfg.quay_length_m - vessel_span)
    positions = [float(p) for p in range(0, int(max_pos) + 1, int(cfg.space_step_m))]
    preferred = min(max(call.preferred_pos_m, 0.0), max_pos)
    snapped = round(preferred / cfg.space_step_m) * cfg.space_step_m
    if snapped not in positions:
        positions.append(float(snapped))
    return sorted(set(positions), key=lambda p: (abs(p - preferred), p))


def can_place(
    entries: list[ScheduleEntry],
    call: VesselCall,
    start_h: int,
    end_h: int,
    berth_start_m: float,
    qc_count: int,
    cfg: TerminalConfig,
) -> bool:
    berth_end_m = berth_start_m + call.loa_m + cfg.safe_gap_m
    if berth_start_m < 0 or berth_end_m > cfg.quay_length_m:
        return False

    for hour in range(start_h, end_h):
        if qc_usage_at(entries, hour) + qc_count > cfg.total_qc:
            return False

    for entry in entries:
        other_end = entry.berth_start_m + entry.loa_m + cfg.safe_gap_m
        if interval_overlap(start_h, end_h, entry.start_h, entry.end_h) and spatial_overlap(
            berth_start_m, berth_end_m, entry.berth_start_m, other_end
        ):
            return False
    return True


def entry_cost(call: VesselCall, start_h: float, end_h: float, berth_start_m: float, cfg: TerminalConfig) -> float:
    waiting_h = max(0.0, start_h - call.arrival_h)
    delay_h = max(0.0, end_h - call.due_h)
    berth_deviation_m = abs(berth_start_m - call.preferred_pos_m)
    return (
        cfg.waiting_cost_per_h * waiting_h
        + cfg.berth_deviation_cost_per_50m * (berth_deviation_m / 50.0)
        + cfg.delay_cost_per_h * delay_h
    )


def decode_schedule(
    calls: list[VesselCall],
    order: list[int],
    qc_counts: dict[str, int],
    cfg: TerminalConfig,
    algorithm: str,
    max_extra_h: int = 240,
) -> DecodeResult:
    entries: list[ScheduleEntry] = []
    infeasible_count = 0
    horizon_limit = int(max(call.due_h for call in calls) + max_extra_h)

    for idx in order:
        call = calls[idx]
        qc_count = int(max(call.qc_min, min(call.qc_max, qc_counts.get(call.call_id, call.qc_min))))
        dur = duration_h(call, qc_count, cfg)
        earliest = int(math.ceil(call.arrival_h))
        best: tuple[float, int, float] | None = None
        positions = candidate_positions(call, cfg)

        for start_h in range(earliest, horizon_limit + 1, cfg.time_step_h):
            end_h = start_h + dur
            for berth_start_m in positions:
                if not can_place(entries, call, start_h, end_h, berth_start_m, qc_count, cfg):
                    continue
                cost = entry_cost(call, start_h, end_h, berth_start_m, cfg)
                if best is None or (cost, start_h, abs(berth_start_m - call.preferred_pos_m)) < (
                    best[0],
                    best[1],
                    abs(best[2] - call.preferred_pos_m),
                ):
                    best = (cost, start_h, berth_start_m)
            if best is not None and best[1] == start_h:
                break

        if best is None:
            infeasible_count += 1
            start_h = horizon_limit + infeasible_count * 24
            berth_start_m = 0.0
            cost = 1_000_000.0
        else:
            cost, start_h, berth_start_m = best

        end_h = start_h + dur
        entries.append(
            ScheduleEntry(
                algorithm=algorithm,
                call_id=call.call_id,
                vessel_name=call.vessel_name,
                arrival_h=call.arrival_h,
                due_h=call.due_h,
                start_h=float(start_h),
                end_h=float(end_h),
                berth_start_m=float(berth_start_m),
                berth_end_m=float(berth_start_m + call.loa_m),
                loa_m=call.loa_m,
                qc_count=qc_count,
                workload_moves=call.workload_moves,
                teu=call.teu,
                waiting_h=max(0.0, float(start_h) - call.arrival_h),
                delay_h=max(0.0, float(end_h) - call.due_h),
                berth_deviation_m=abs(float(berth_start_m) - call.preferred_pos_m),
                objective_component=cost,
                schedule_type=call.schedule_type,
            )
        )

    objective = sum(entry.objective_component for entry in entries) + infeasible_count * 1_000_000.0
    entries.sort(key=lambda entry: (entry.start_h, entry.berth_start_m, entry.call_id))
    return DecodeResult(tuple(entries), objective, infeasible_count == 0, infeasible_count)


def fixed_qc_counts(calls: list[VesselCall], fixed_qc: int = 4) -> dict[str, int]:
    return {call.call_id: max(call.qc_min, min(call.qc_max, fixed_qc)) for call in calls}


def greedy_qc_counts(calls: list[VesselCall], cfg: TerminalConfig) -> dict[str, int]:
    result: dict[str, int] = {}
    for call in calls:
        best_q = call.qc_min
        for q in range(call.qc_min, call.qc_max + 1):
            dur = duration_h(call, q, cfg)
            if call.arrival_h + dur <= call.due_h:
                best_q = q
                break
            best_q = q
        result[call.call_id] = best_q
    return result


def fcfs_order(calls: list[VesselCall]) -> list[int]:
    return sorted(range(len(calls)), key=lambda i: (calls[i].arrival_h, calls[i].due_h, calls[i].call_id))


def lpt_order(calls: list[VesselCall]) -> list[int]:
    return sorted(range(len(calls)), key=lambda i: (-calls[i].workload_moves, calls[i].arrival_h, calls[i].call_id))


def edd_order(calls: list[VesselCall]) -> list[int]:
    return sorted(range(len(calls)), key=lambda i: (calls[i].due_h, calls[i].arrival_h, calls[i].call_id))


def tournament(population: list[tuple[list[int], dict[str, int], float]], rng: random.Random, k: int = 3) -> tuple[list[int], dict[str, int], float]:
    sample = rng.sample(population, min(k, len(population)))
    return min(sample, key=lambda item: item[2])


def order_crossover(a: list[int], b: list[int], rng: random.Random) -> list[int]:
    n = len(a)
    if n < 3:
        return a[:]
    i, j = sorted(rng.sample(range(n), 2))
    child: list[int | None] = [None] * n
    child[i:j] = a[i:j]
    fill = [x for x in b if x not in child]
    pos = 0
    for idx in range(n):
        if child[idx] is None:
            child[idx] = fill[pos]
            pos += 1
    return [int(x) for x in child]


def mutate_order(order: list[int], rng: random.Random) -> None:
    if len(order) < 2:
        return
    i, j = rng.sample(range(len(order)), 2)
    order[i], order[j] = order[j], order[i]


def mutate_qc(qc_counts: dict[str, int], calls_by_id: dict[str, VesselCall], rng: random.Random) -> None:
    call_id = rng.choice(list(qc_counts.keys()))
    call = calls_by_id[call_id]
    delta = rng.choice([-1, 1])
    qc_counts[call_id] = max(call.qc_min, min(call.qc_max, qc_counts[call_id] + delta))


def initial_population(calls: list[VesselCall], cfg: TerminalConfig, size: int, rng: random.Random) -> list[tuple[list[int], dict[str, int]]]:
    seeds: list[tuple[list[int], dict[str, int]]] = [
        (fcfs_order(calls), fixed_qc_counts(calls, 4)),
        (fcfs_order(calls), greedy_qc_counts(calls, cfg)),
        (edd_order(calls), greedy_qc_counts(calls, cfg)),
        (lpt_order(calls), greedy_qc_counts(calls, cfg)),
    ]
    while len(seeds) < size:
        order = fcfs_order(calls)
        swaps = rng.randint(1, max(1, len(calls) // 2))
        for _ in range(swaps):
            mutate_order(order, rng)
        qc = greedy_qc_counts(calls, cfg)
        for _ in range(rng.randint(1, max(1, len(calls) // 2))):
            mutate_qc(qc, {call.call_id: call for call in calls}, rng)
        seeds.append((order, qc))
    return seeds[:size]


def run_ga(
    calls: list[VesselCall],
    cfg: TerminalConfig,
    algorithm: str,
    optimize_qc: bool,
    seed: int = 42,
    population_size: int = 48,
    generations: int = 90,
    crossover_rate: float = 0.8,
    mutation_rate: float = 0.25,
) -> tuple[DecodeResult, list[dict]]:
    rng = random.Random(seed)
    calls_by_id = {call.call_id: call for call in calls}
    raw_population = initial_population(calls, cfg, population_size, rng)
    if not optimize_qc:
        raw_population = [(order, fixed_qc_counts(calls, 4)) for order, _qc in raw_population]

    history: list[dict] = []
    best_result: DecodeResult | None = None
    best_order: list[int] | None = None
    best_qc: dict[str, int] | None = None

    for generation in range(generations):
        evaluated: list[tuple[list[int], dict[str, int], float]] = []
        for order, qc_counts in raw_population:
            result = decode_schedule(calls, order, qc_counts, cfg, algorithm)
            evaluated.append((order, qc_counts, result.objective))
            if best_result is None or result.objective < best_result.objective:
                best_result = result
                best_order = order[:]
                best_qc = dict(qc_counts)

        evaluated.sort(key=lambda item: item[2])
        history.append(
            {
                "generation": generation,
                "best_objective": round(evaluated[0][2], 4),
                "mean_objective": round(mean(item[2] for item in evaluated), 4),
            }
        )
        next_population: list[tuple[list[int], dict[str, int]]] = [
            (evaluated[0][0][:], dict(evaluated[0][1])),
            (evaluated[1][0][:], dict(evaluated[1][1])),
        ]
        while len(next_population) < population_size:
            p1 = tournament(evaluated, rng)
            p2 = tournament(evaluated, rng)
            if rng.random() < crossover_rate:
                order = order_crossover(p1[0], p2[0], rng)
            else:
                order = p1[0][:]
            qc = dict(p1[1])
            if optimize_qc:
                for call_id in qc:
                    if rng.random() < 0.5:
                        qc[call_id] = p2[1][call_id]
            if rng.random() < mutation_rate:
                mutate_order(order, rng)
            if optimize_qc and rng.random() < mutation_rate:
                mutate_qc(qc, calls_by_id, rng)
            if not optimize_qc:
                qc = fixed_qc_counts(calls, 4)
            next_population.append((order, qc))
        raw_population = next_population

    assert best_result is not None and best_order is not None and best_qc is not None
    # Re-decode with best genes to ensure algorithm label is correct.
    return decode_schedule(calls, best_order, best_qc, cfg, algorithm), history


def compute_metrics(entries: tuple[ScheduleEntry, ...], cfg: TerminalConfig, scenario: str, objective: float, infeasible_count: int) -> Metrics:
    if not entries:
        return Metrics("", scenario, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, objective, infeasible_count)
    algorithm = entries[0].algorithm
    makespan_h = max(entry.end_h for entry in entries)
    min_start_h = min(entry.start_h for entry in entries)
    horizon_h = max(1.0, makespan_h - min(0.0, min_start_h))
    total_workload = sum(entry.workload_moves for entry in entries)
    total_qc_hours = sum(entry.qc_count * (entry.end_h - entry.start_h) for entry in entries)
    weighted_berth_hours = sum((entry.loa_m + cfg.safe_gap_m) * (entry.end_h - entry.start_h) for entry in entries)
    return Metrics(
        algorithm=algorithm,
        scenario=scenario,
        vessel_count=len(entries),
        total_waiting_h=round(sum(entry.waiting_h for entry in entries), 3),
        avg_waiting_h=round(mean(entry.waiting_h for entry in entries), 3),
        total_delay_h=round(sum(entry.delay_h for entry in entries), 3),
        max_delay_h=round(max(entry.delay_h for entry in entries), 3),
        makespan_h=round(makespan_h, 3),
        total_workload_moves=total_workload,
        daily_throughput_moves=round(total_workload / max(1.0, makespan_h / 24.0), 3),
        qc_utilization=round(total_qc_hours / (cfg.total_qc * horizon_h), 4),
        berth_occupancy=round(weighted_berth_hours / (cfg.quay_length_m * horizon_h), 4),
        objective_value=round(objective, 3),
        infeasible_count=infeasible_count,
    )


def entries_to_rows(entries: Iterable[ScheduleEntry]) -> list[dict]:
    return [
        {
            "algorithm": e.algorithm,
            "call_id": e.call_id,
            "vessel_name": e.vessel_name,
            "arrival_h": e.arrival_h,
            "due_h": e.due_h,
            "start_h": e.start_h,
            "end_h": e.end_h,
            "berth_start_m": e.berth_start_m,
            "berth_end_m": e.berth_end_m,
            "loa_m": e.loa_m,
            "qc_count": e.qc_count,
            "workload_moves": e.workload_moves,
            "teu": e.teu,
            "waiting_h": e.waiting_h,
            "delay_h": e.delay_h,
            "berth_deviation_m": e.berth_deviation_m,
            "objective_component": round(e.objective_component, 3),
            "schedule_type": e.schedule_type,
        }
        for e in entries
    ]


def metrics_to_rows(metrics: Iterable[Metrics]) -> list[dict]:
    return [metric.__dict__ for metric in metrics]


def build_qc_usage_rows(entries_by_algorithm: dict[str, tuple[ScheduleEntry, ...]], scenario: str, cfg: TerminalConfig) -> list[dict]:
    rows: list[dict] = []
    for algorithm, entries in entries_by_algorithm.items():
        if not entries:
            continue
        max_h = int(math.ceil(max(entry.end_h for entry in entries)))
        for hour in range(0, max_h + 1):
            used = sum(entry.qc_count for entry in entries if entry.start_h <= hour < entry.end_h)
            rows.append(
                {
                    "scenario": scenario,
                    "algorithm": algorithm,
                    "hour": hour,
                    "qc_used": used,
                    "qc_total": cfg.total_qc,
                }
            )
    return rows


def save_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

