"""Command-line entry point for one scheduling experiment."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

import pandas as pd

from .data import load_instance, routing_artifacts, validate_schedule
from .decoder import decode_insertion
from .ga import GAConfig, run_ga
from .routes import animate_schedule


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the genetic algorithm on a synthetic drayage instance."
    )
    parser.add_argument(
        "--instance",
        type=Path,
        default=Path("synthetic/instances/tiny"),
        help="instance directory (orders.csv, vehicles.csv, scenario_config.json)",
    )
    parser.add_argument(
        "--travel",
        type=Path,
        help="travel_data.csv override; defaults to the instance's travel data",
    )
    parser.add_argument("--population", type=int, default=100)
    parser.add_argument("--generations", type=int, default=200)
    parser.add_argument("--tournament", type=int, default=3)
    parser.add_argument("--crossover", type=float, default=0.9)
    parser.add_argument("--mutation", type=float, default=0.1)
    parser.add_argument("--elitism", type=int, default=2)
    parser.add_argument("--patience", type=int, default=50)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--decoder",
        choices=("append", "insertion"),
        default="append",
        help="fast append decoder or slower insertion decoder",
    )
    parser.add_argument(
        "--polish",
        action="store_true",
        help="re-decode the best chromosome with the insertion decoder",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="output directory (default: results/<instance> or results/traffic_refined/<instance>)",
    )
    parser.add_argument("--animate", action="store_true", help="write schedule.gif")
    parser.add_argument("--frames", type=int, default=80)
    parser.add_argument("--fps", type=int, default=10)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    instance = load_instance(args.instance, args.travel)
    scenario = instance.config.get("scenario", "S0")
    results_dir = Path("results") / "traffic_refined" if scenario == "TL1" else Path("results")
    output_dir = args.out or results_dir / instance.name
    _, _, routing_weight = routing_artifacts(instance.config)
    output_dir.mkdir(parents=True, exist_ok=True)

    config = GAConfig(
        population_size=args.population,
        generations=args.generations,
        tournament_size=args.tournament,
        crossover_probability=args.crossover,
        mutation_probability=args.mutation,
        elitism=args.elitism,
        patience=args.patience,
    )

    results = []
    histories = []
    for run_index in range(args.runs):
        seed = args.seed + run_index
        print(
            f"[run {run_index + 1}/{args.runs}] instance={instance.name} "
            f"seed={seed} pop={config.population_size} gen={config.generations}"
        )
        result = run_ga(instance, config, seed=seed, mode=args.decoder)
        results.append(result)
        history = result.history.copy()
        history.insert(0, "run", run_index + 1)
        history.insert(1, "seed", seed)
        histories.append(history)
        print(
            f"  best fitness={result.best_schedule.fitness} "
            f"generations={result.generations_run} "
            f"evaluations={result.unique_evaluations}"
        )

    best_result = min(results, key=lambda result: (result.best_schedule.fitness, result.best_chromosome))
    best_schedule = best_result.best_schedule
    polished = False
    if args.polish:
        candidate = decode_insertion(instance, best_result.best_chromosome)
        if candidate.fitness < best_schedule.fitness:
            best_schedule = candidate
            polished = True

    best_schedule.to_csv(output_dir / "best_schedule.csv")
    pd.concat(histories, ignore_index=True).to_csv(
        output_dir / "ga_history.csv", index=False
    )

    validation = None
    if not best_schedule.unserved:
        validation = validate_schedule(instance, best_schedule)

    summary = {
        "instance": instance.name,
        "scenario": scenario,
        "routing_weight": routing_weight,
        "seed": best_result.seed,
        "decoder": args.decoder,
        "polished": polished,
        "config": asdict(config),
        "best_fitness": list(best_schedule.fitness),
        "unserved_orders": list(best_schedule.unserved),
        "vehicles_used": list(best_schedule.vehicles_used),
        "active_span_min": best_schedule.active_span,
        "makespan_min": best_schedule.makespan,
        "validation": validation,
        "runs": [
            {
                "seed": result.seed,
                "fitness": list(result.best_schedule.fitness),
                "generations_run": result.generations_run,
                "unique_evaluations": result.unique_evaluations,
            }
            for result in results
        ],
    }
    (output_dir / "run_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    print(f"wrote {output_dir / 'best_schedule.csv'}")
    print(f"wrote {output_dir / 'ga_history.csv'}")
    print(f"wrote {output_dir / 'run_summary.json'}")
    if validation is not None:
        print(
            "validated: "
            f"vehicles={validation['reference_vehicles_used']} "
            f"active={validation['reference_active_span_min']:.3f} "
            f"makespan={validation['reference_makespan_min']:.3f}"
        )
    else:
        print(f"warning: {len(best_schedule.unserved)} orders unserved")

    if args.animate and not best_schedule.unserved:
        gif_path = animate_schedule(
            instance,
            best_schedule,
            output_gif=output_dir / "schedule.gif",
            output_preview=output_dir / "schedule_preview.png",
            frames=args.frames,
            fps=args.fps,
        )
        print(f"wrote {gif_path}")
        print(f"wrote {output_dir / 'schedule_preview.png'}")
    elif args.animate:
        print("animation skipped because the schedule is incomplete")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
