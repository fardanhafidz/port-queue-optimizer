"""From-scratch Discrete Grey Wolf Optimizer (DGWO) for drayage scheduling.

Implements a discrete permutation-based adaptation of Grey Wolf Optimizer
(Mirjalili et al., 2014) operating on the exact same permutation-based
schedule decoders and lexicographic fitness used by ``scheduler.ga``.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import time
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .data import Instance, Schedule, load_instance, validate_schedule
from .decoder import decode, decode_fitness
from .ga import _seed_chromosomes, order_crossover, swap_mutation

COMPARISON_COLUMNS = (
    "algorithm",
    "instance",
    "scenario",
    "decoder",
    "run",
    "seed",
    "unserved_orders",
    "vehicles_used",
    "active_span_min",
    "runtime_sec",
    "fitness_evaluations",
    "feasible",
)

Fitness = tuple[int, int, int, float]


@dataclass(frozen=True)
class GWOConfig:
    pack_size: int = 30
    iterations: int = 40
    patience: int = 20
    a_start: float = 2.0
    use_heuristic_seeds: bool = True


@dataclass
class GWOResult:
    seed: int
    best_chromosome: tuple[int, ...]
    best_schedule: Schedule
    history: pd.DataFrame
    iterations_run: int
    unique_evaluations: int
    total_evaluations: int


def _insert_mutation(
    chromosome: tuple[int, ...],
    rng: np.random.Generator,
) -> tuple[int, ...]:
    """Remove one gene and re-insert it at a different random position."""
    n = len(chromosome)
    if n < 2:
        return chromosome
    src, dst = (int(x) for x in rng.choice(n, size=2, replace=False))
    genes = list(chromosome)
    gene = genes.pop(src)
    genes.insert(dst, gene)
    return tuple(genes)


def _random_local_move(
    chromosome: tuple[int, ...],
    rng: np.random.Generator,
) -> tuple[int, ...]:
    if rng.random() < 0.5:
        return _insert_mutation(chromosome, rng)
    return swap_mutation(chromosome, rng)


def _update_leaders(
    leaders: list[tuple[Fitness, tuple[int, ...]]],
    candidates: list[tuple[Fitness, tuple[int, ...]]],
) -> list[tuple[Fitness, tuple[int, ...]]]:
    """Keep top-3 (alpha, beta, delta) leaders, preferring distinct permutations."""
    pool = sorted(
        list(leaders) + list(candidates),
        key=lambda item: (item[0], item[1]),
    )
    selected: list[tuple[Fitness, tuple[int, ...]]] = []
    seen_perms: set[tuple[int, ...]] = set()

    for entry in pool:
        if entry[1] not in seen_perms:
            selected.append(entry)
            seen_perms.add(entry[1])
            if len(selected) == 3:
                return selected

    for entry in pool:
        if len(selected) == 3:
            break
        selected.append(entry)

    while selected and len(selected) < 3:
        selected.append(selected[-1])
    return selected


def _evaluate_pack(
    instance: Instance,
    pack: list[tuple[int, ...]],
    mode: str,
    cache: dict[tuple[int, ...], Fitness],
) -> tuple[list[Fitness], int]:
    fitnesses: list[Fitness] = []
    for perm in pack:
        if perm not in cache:
            cache[perm] = decode_fitness(instance, perm, mode=mode)
        fitnesses.append(cache[perm])
    return fitnesses, len(pack)


def _initial_pack(
    instance: Instance,
    pack_size: int,
    use_heuristic_seeds: bool,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    n = instance.n_orders
    pack: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()

    if use_heuristic_seeds:
        for perm in _seed_chromosomes(instance):
            if perm not in seen:
                pack.append(perm)
                seen.add(perm)
            if len(pack) >= pack_size:
                return pack

    attempts = 0
    max_attempts = max(1000, pack_size * 50)
    while len(pack) < pack_size and attempts < max_attempts:
        perm = tuple(int(x) for x in rng.permutation(n))
        attempts += 1
        if perm not in seen:
            pack.append(perm)
            seen.add(perm)

    while len(pack) < pack_size:
        pack.append(pack[len(pack) % len(pack)])
    return pack


def _step_pack(
    pack: list[tuple[int, ...]],
    leaders: list[tuple[Fitness, tuple[int, ...]]],
    a: float,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    """Update wolf pack positions in permutation space via GWO hierarchy."""
    leader_perms = (leaders[0][1], leaders[1][1], leaders[2][1])
    leader_probs = (0.50, 0.30, 0.20)
    n = len(leader_perms[0])
    k_cap = min(6, max(1, n // 2))

    next_pack: list[tuple[int, ...]] = []
    for idx, wolf in enumerate(pack):
        a_scalar = 2.0 * a * float(rng.random()) - a
        leader_idx = int(rng.choice(3, p=leader_probs))
        leader = leader_perms[leader_idx]

        if abs(a_scalar) < 1.0:
            # Exploitation: encircle alpha/beta/delta via Order Crossover + local move.
            if wolf == leader:
                child = _random_local_move(wolf, rng)
            else:
                if rng.random() < 0.5:
                    child = order_crossover(leader, wolf, rng)
                else:
                    child = order_crossover(wolf, leader, rng)
                if rng.random() < 0.2:
                    child = _random_local_move(child, rng)
        else:
            # Exploration: search away via random pack crossover or multi-move perturbation.
            if len(pack) > 1 and rng.random() < 0.5:
                other_idx = int(rng.integers(0, len(pack) - 1))
                if other_idx >= idx:
                    other_idx += 1
                child = order_crossover(wolf, pack[other_idx], rng)
                child = _random_local_move(child, rng)
            else:
                k_moves = min(k_cap, max(2, int(round(abs(a_scalar) * 2.0))))
                child = wolf
                for _ in range(k_moves):
                    child = _random_local_move(child, rng)
        next_pack.append(child)
    return next_pack


def run_gwo(
    instance: Instance,
    config: GWOConfig,
    seed: int,
    mode: str = "append",
) -> GWOResult:
    """Run one independent Discrete GWO run and return the best decoded schedule."""
    if config.pack_size < 1:
        raise ValueError("pack_size must be positive")
    if config.iterations < 0:
        raise ValueError("iterations must be non-negative")
    if config.a_start < 0.0:
        raise ValueError("a_start must be non-negative")

    rng = np.random.default_rng(seed)
    cache: dict[tuple[int, ...], Fitness] = {}
    total_evaluations = 0

    pack = _initial_pack(instance, config.pack_size, config.use_heuristic_seeds, rng)
    fitnesses, eval_count = _evaluate_pack(instance, pack, mode, cache)
    total_evaluations += eval_count

    leaders = _update_leaders([], list(zip(fitnesses, pack)))
    best_fitness = leaders[0][0]
    best_chromosome = leaders[0][1]
    no_improvement = 0
    history: list[dict[str, float | int]] = []

    def record(iteration: int, a_val: float) -> None:
        alpha_fit = leaders[0][0]
        feasible = [f for f in fitnesses if f[0] == 0]
        history.append(
            {
                "iteration": iteration,
                "best_U": alpha_fit[0],
                "best_V": alpha_fit[1],
                "best_F1": alpha_fit[2],
                "best_F2": alpha_fit[3],
                "mean_F1": float(np.mean([f[2] for f in feasible]))
                if feasible
                else float("nan"),
                "mean_F2": float(np.mean([f[3] for f in feasible]))
                if feasible
                else float("nan"),
                "feasible_ratio": len(feasible) / len(fitnesses),
                "a": float(a_val),
            }
        )

    record(0, config.a_start)

    for iteration in range(1, config.iterations + 1):
        a = (
            config.a_start * (1.0 - (iteration - 1) / max(config.iterations - 1, 1))
            if config.iterations > 1
            else 0.0
        )

        pack = _step_pack(pack, leaders, a, rng)
        fitnesses, eval_count = _evaluate_pack(instance, pack, mode, cache)
        total_evaluations += eval_count
        leaders = _update_leaders(leaders, list(zip(fitnesses, pack)))

        alpha_fit = leaders[0][0]
        if alpha_fit < best_fitness:
            best_fitness = alpha_fit
            best_chromosome = leaders[0][1]
            no_improvement = 0
        else:
            no_improvement += 1

        record(iteration, a)

        if config.patience > 0 and no_improvement >= config.patience:
            break

    best_schedule = decode(instance, best_chromosome, mode=mode)
    return GWOResult(
        seed=seed,
        best_chromosome=best_chromosome,
        best_schedule=best_schedule,
        history=pd.DataFrame(history),
        iterations_run=len(history) - 1,
        unique_evaluations=len(cache),
        total_evaluations=total_evaluations,
    )


def run_independent_gwo(
    instance: Instance,
    config: GWOConfig,
    seeds: Iterable[int],
    mode: str = "append",
) -> list[GWOResult]:
    return [run_gwo(instance, config, int(seed), mode=mode) for seed in seeds]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Discrete Grey Wolf Optimizer (DGWO) on a synthetic drayage instance."
    )
    parser.add_argument(
        "--instance",
        type=Path,
        default=Path("synthetic/instances/baseline_100"),
        help="instance directory (orders.csv, vehicles.csv, scenario_config.json)",
    )
    parser.add_argument(
        "--travel",
        type=Path,
        default=None,
        help="travel_data.csv override; defaults to the instance's travel data",
    )
    parser.add_argument("--pack", type=int, default=30, help="wolf pack size")
    parser.add_argument("--iterations", type=int, default=40, help="max iterations")
    parser.add_argument("--patience", type=int, default=20, help="early stopping patience")
    parser.add_argument(
        "--decoder",
        choices=("append", "insertion"),
        default="append",
        help="schedule decoder",
    )
    parser.add_argument("--runs", type=int, default=5, help="number of independent runs")
    parser.add_argument("--seed", type=int, default=42, help="starting seed")
    parser.add_argument(
        "--no-heuristic-seeds",
        action="store_true",
        help="disable heuristic seeding in initial pack",
    )
    parser.add_argument(
        "--out-csv",
        type=Path,
        default=None,
        help="write 12-column COMPARISON_DATA_CONTRACT CSV to this path",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="optional directory to save best_schedule.csv, dgwo_history.csv, and run_summary.json",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    instance = load_instance(args.instance, args.travel)
    scenario = str(instance.config.get("scenario", "S0"))

    config = GWOConfig(
        pack_size=args.pack,
        iterations=args.iterations,
        patience=args.patience,
        use_heuristic_seeds=not args.no_heuristic_seeds,
    )

    results: list[GWOResult] = []
    histories: list[pd.DataFrame] = []
    comparison_rows: list[dict[str, Any]] = []
    run_details: list[dict[str, Any]] = []

    for run_index in range(args.runs):
        seed = args.seed + run_index
        started = time.perf_counter()
        result = run_gwo(instance, config, seed=seed, mode=args.decoder)
        runtime_sec = time.perf_counter() - started
        results.append(result)

        validation = None
        validation_error = None
        if not result.best_schedule.unserved:
            try:
                validation = validate_schedule(instance, result.best_schedule)
            except Exception as exc:
                validation_error = f"{type(exc).__name__}: {exc}"
        feasible = bool(validation is not None and validation.get("feasible", False))

        history = result.history.copy()
        history.insert(0, "run", run_index + 1)
        history.insert(1, "seed", seed)
        histories.append(history)

        comparison_rows.append(
            {
                "algorithm": "DGWO",
                "instance": instance.name,
                "scenario": scenario,
                "decoder": args.decoder,
                "run": run_index + 1,
                "seed": seed,
                "unserved_orders": result.best_schedule.n_unserved,
                "vehicles_used": result.best_schedule.n_vehicles,
                "active_span_min": result.best_schedule.active_span,
                "runtime_sec": runtime_sec,
                "fitness_evaluations": result.unique_evaluations,
                "feasible": feasible,
            }
        )
        run_details.append(
            {
                "run": run_index + 1,
                "seed": seed,
                "fitness": list(result.best_schedule.fitness),
                "iterations_run": result.iterations_run,
                "unique_evaluations": result.unique_evaluations,
                "total_evaluations": result.total_evaluations,
                "runtime_sec": runtime_sec,
                "feasible": feasible,
                "validation_error": validation_error,
            }
        )
        print(
            f"[DGWO run {run_index + 1}/{args.runs}] "
            f"instance={instance.name} scenario={scenario} seed={seed} "
            f"fitness={result.best_schedule.fitness} iters={result.iterations_run} "
            f"unique_evals={result.unique_evaluations} time={runtime_sec:.3f}s feasible={feasible}"
        )

    comparison_df = pd.DataFrame(comparison_rows, columns=list(COMPARISON_COLUMNS))
    if args.out_csv is not None:
        args.out_csv.parent.mkdir(parents=True, exist_ok=True)
        comparison_df.to_csv(args.out_csv, index=False)
        print(f"wrote {args.out_csv}")

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        best_result = min(
            results,
            key=lambda item: (item.best_schedule.fitness, item.best_chromosome),
        )
        best_schedule = best_result.best_schedule
        best_schedule.to_csv(args.out_dir / "best_schedule.csv")
        pd.concat(histories, ignore_index=True).to_csv(
            args.out_dir / "dgwo_history.csv", index=False
        )
        comparison_df.to_csv(args.out_dir / "comparison_runs.csv", index=False)

        best_validation = None
        if not best_schedule.unserved:
            best_validation = validate_schedule(instance, best_schedule)
        summary = {
            "instance": instance.name,
            "scenario": scenario,
            "algorithm": "DGWO",
            "decoder": args.decoder,
            "seed": best_result.seed,
            "config": asdict(config),
            "best_fitness": list(best_schedule.fitness),
            "unserved_orders": list(best_schedule.unserved),
            "vehicles_used": list(best_schedule.vehicles_used),
            "active_span_min": best_schedule.active_span,
            "makespan_min": best_schedule.makespan,
            "validation": best_validation,
            "runs": run_details,
        }
        (args.out_dir / "run_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote {args.out_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
