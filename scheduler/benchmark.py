"""Run the TL1 scheduling experiments with resumable per-run checkpoints."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sqlite3
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from .data import REPO_ROOT, load_instance
from .decoder import decode, decode_fitness
from .ga import GAConfig, _seed_chromosomes, run_ga
from .native_decoder import NativeDecoder, build_decoder
from synthetic.validate_instance import validate_instance

RESULTS = REPO_ROOT / "results"
ALGORITHM_SEEDS = (7, 21, 42, 123, 2026)
GREEDY_ORDERS = ("LPT", "SPT", "EDD", "Earliest", "Longest outbound", "Least slack", "Input order")
GA_CONFIG = GAConfig(population_size=16, generations=12, patience=0)
MAX_RUNTIME_SEC = 30
TOL = 1e-7


def benchmark_jobs(instances):
    rows = []
    for phase, data in (("scalability", instances[instances.difficulty == "D3"]),
                        ("time_window_difficulty", instances[instances.difficulty != "D3"]),
                        ("mutation_ablation", instances[(instances.difficulty == "D3") & (instances.n_orders == 1000)])):
        for row in data.itertuples(index=False):
            for mode in ("append", "insertion"):
                methods = [("GA 5 swaps", seed, -1) for seed in ALGORITHM_SEEDS] if phase == "mutation_ablation" else [
                    *((f"Greedy {name}", None, index) for index, name in enumerate(GREEDY_ORDERS)),
                    *(("GA", seed, -1) for seed in ALGORITHM_SEEDS),
                ]
                for method, seed, index in methods:
                    run_id = f"{phase}/{row.instance_id}/{method}/{mode}/{seed}"
                    rows.append({"run_id": run_id, "phase": phase, "instance_id": row.instance_id,
                                 "path": row.path, "dataset_seed": row.dataset_seed, "n_orders": row.n_orders,
                                 "difficulty": row.difficulty, "algorithm": method, "decoder": mode,
                                 "algorithm_seed": seed, "greedy_index": index})
    return rows


def schedule_metrics(instance, schedule):
    rows = schedule.rows
    known = rows[rows.order_id.isin(instance.order_ids)].drop_duplicates("order_id")
    timeline = known.merge(instance.orders, on="order_id").merge(instance.vehicles, on="vehicle_id")
    timeline = timeline.sort_values(["vehicle_id", "start_min"])
    arrival = timeline.start_min + timeline.loading_min + timeline.outbound_travel_min
    expected_finish = timeline.service_start_min + timeline.service_min + timeline.inbound_travel_min + timeline.return_handling_min
    previous_finish = timeline.groupby("vehicle_id").finish_min.transform(lambda times: times.cummax().shift())
    violations = {
        "unknown_order_rows": int((~rows.order_id.isin(instance.order_ids)).sum()),
        "unknown_vehicle_rows": int((~rows.vehicle_id.isin(instance.vehicle_ids)).sum()),
        "duplicate_orders": int(rows.order_id.duplicated().sum()),
        "service_before_arrival": int((timeline.service_start_min < arrival - TOL).sum()),
        "finish_time_violations": int((abs(timeline.finish_min - expected_finish) > TOL).sum()),
        "time_window_violations": int(((timeline.service_start_min < timeline.tw_earliest_min - TOL)
                                       | (timeline.service_start_min > timeline.tw_latest_min + TOL)).sum()),
        "shift_violations": int(((timeline.start_min < timeline.shift_start_min - TOL)
                                 | (timeline.finish_min > timeline.shift_end_min + TOL)).sum()),
        "overlapping_orders": int((timeline.start_min < previous_finish - TOL).sum()),
    }
    served = len(known)
    validator_error = ""
    try:
        independent = validate_instance(instance.orders, instance.vehicles, rows, instance.travel, instance.config)
    except ValueError as error:
        validator_error = str(error)
    feasible = not validator_error
    if feasible != (served == instance.n_orders and not any(violations.values())):
        raise ValueError(f"Independent validator and schedule checks disagree: {validator_error}")
    if set(schedule.unserved) != set(instance.order_ids) - set(known.order_id):
        raise ValueError("Decoded unserved list differs from missing order IDs")

    per_vehicle = timeline.groupby("vehicle_id").agg(
        workload_min=("trip_duration_min", "sum"), first=("start_min", "min"), last=("finish_min", "max"),
    )
    active = float((per_vehicle["last"] - per_vehicle["first"]).sum())
    customer_wait = float((timeline.service_start_min - arrival).clip(lower=0).sum())
    idle = float((timeline.start_min - previous_finish).clip(lower=0).sum())
    work = float(per_vehicle.workload_min.sum())
    nonproductive = active - work
    if feasible:
        # CSV fields are rounded to 9 decimals. This allows their errors to accumulate across orders.
        accumulated_tolerance = max(TOL, len(rows) * 2e-9)
        if nonproductive < -accumulated_tolerance or abs(nonproductive - idle - customer_wait) > accumulated_tolerance:
            raise ValueError("Invalid active-time decomposition")
        if not np.isclose(independent["reference_active_span_min"], schedule.active_span, rtol=0, atol=TOL):
            raise ValueError("Decoded active time differs from validated schedule")

    lower = instance.config["fleet_lower_bound"]
    vehicles_used = len(per_vehicle)
    if vehicles_used != schedule.n_vehicles:
        raise ValueError("Decoded vehicle count differs from the rows")
    return {
        "feasible": feasible, "validation_message": validator_error, "served_orders": served,
        "unserved_orders": instance.n_orders - served, **violations,
        "vehicles_used": vehicles_used, "vehicles_available": instance.n_vehicles,
        "fleet_lower_bound": lower, "fleet_utilization_pct": 100 * vehicles_used / instance.n_vehicles,
        "fleet_gap_lb_pct": 100 * (vehicles_used - lower) / lower if feasible else None,
        "total_workload_min": float(instance.trip_duration.sum()), "served_workload_min": work,
        "total_active_min": active, "customer_waiting_min": customer_wait, "internal_idle_min": idle,
        "nonproductive_min": max(0.0, nonproductive),
        "mean_vehicle_workload_min": float(per_vehicle.workload_min.mean()) if vehicles_used else None,
        "max_vehicle_workload_min": float(per_vehicle.workload_min.max()) if vehicles_used else None,
        "sd_vehicle_workload_min": float(per_vehicle.workload_min.std(ddof=0)) if vehicles_used else None,
        "makespan_min": float(per_vehicle["last"].max()) if vehicles_used else 0,
    }, per_vehicle.workload_min.to_dict() if feasible else {}


def run_one(instance, job, backend, library, initial_orders):
    mode, seed = job["decoder"], job["algorithm_seed"]
    if backend == "native":
        native = NativeDecoder(instance, mode, library)
        optimize, materialize = native.fitness, native.schedule
    else:
        def optimize(chromosome):
            return decode_fitness(instance, chromosome, mode)

        def materialize(chromosome):
            return decode(instance, chromosome, mode)

    tick = perf_counter()
    if seed is None:
        schedule = materialize(initial_orders[job["greedy_index"]])
        runtime = perf_counter() - tick
        trace = pd.DataFrame()
        search = {"population_size": 0, "generations_run": 0, "fitness_requests": 1,
                  "unique_evaluations": 1, "runtime_per_generation_sec": None,
                  "time_to_best_sec": runtime, "mutation_swaps": 0, "best_generation": 0}
    else:
        swaps = 5 if job["phase"] == "mutation_ablation" else 1
        config = GAConfig(**{**asdict(GA_CONFIG), "mutation_swaps": swaps})
        result = run_ga(instance, config, seed, mode, fitness_evaluator=optimize,
                        schedule_decoder=materialize, trace=True, max_runtime_sec=MAX_RUNTIME_SEC)
        runtime = perf_counter() - tick
        schedule, trace = result.best_schedule, result.history
        # With elitism the first occurrence of the final tuple marks the best generation.
        columns = ["best_U", "best_V", "best_F1", "best_F2"]
        best = trace[(trace[columns] == schedule.fitness).all(axis=1)].iloc[0]
        last = trace.iloc[-1]
        search = {
            "population_size": config.population_size, "generations_run": result.generations_run,
            "fitness_requests": int(last.fitness_requests), "unique_evaluations": result.unique_evaluations,
            "runtime_per_generation_sec": (last.elapsed_sec - trace.iloc[0].elapsed_sec) / result.generations_run
                                          if result.generations_run else None,
            "time_to_best_sec": float(best.elapsed_sec), "mutation_swaps": swaps,
            "best_generation": int(best.generation),
            "final_unique_ratio": float(last.unique_chromosome_ratio),
            "final_mean_hamming_to_best": float(last.mean_hamming_to_best),
        }
    metrics, workloads = schedule_metrics(instance, schedule)
    status = "complete" if seed is None or search["generations_run"] == GA_CONFIG.generations else "budget_limit"
    return dict(job, **metrics, **search, status=status, runtime_sec=runtime, backend=backend), trace, workloads


def write_table(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    frame.to_csv(temp, index=False)
    temp.replace(path)


def summarize(raw, dimensions):
    rows = []
    fields = ["vehicles_used", "fleet_gap_lb_pct", "fleet_utilization_pct", "fleet_reduction_pct", "total_active_min",
              "nonproductive_min", "customer_waiting_min", "internal_idle_min", "makespan_min"]
    for key, group in raw.groupby(dimensions, sort=True):
        feasible = group[group.feasible]
        row = dict(zip(dimensions, key))
        row.update(runs=len(group), feasible_runs=len(feasible), feasible_run_rate=len(feasible) / len(group))
        for field, frame in [("runtime_sec", group), ("time_to_best_sec", group), ("unique_evaluations", group),
                             ("unserved_orders", group), ("served_orders", group),
                             *((f, feasible) for f in fields)]:
            values = pd.to_numeric(frame[field], errors="coerce").dropna()
            for name, method in (("min", "min"), ("mean", "mean"), ("median", "median"),
                                 ("max", "max"), ("sd", "std")):
                row[f"{field}_{name}"] = getattr(values, method)() if len(values) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def export_results(db, output_root):
    records, traces, vehicle_rows = [], [], []
    pending = []
    for run_id, status, job, values, trace, workloads in db.execute(
        "SELECT run_id, status, job, result, trace, workloads FROM runs ORDER BY rowid"
    ):
        pending.append({**json.loads(job), "status": status})
        if values is None:
            continue
        record = json.loads(values)
        records.append(record)
        if trace is not None:
            traces.extend(dict(row, run_id=run_id) for row in json.loads(trace))
        if workloads is not None:
            vehicle_rows.extend({"run_id": run_id, "vehicle_id": vehicle, "workload_min": work}
                                for vehicle, work in json.loads(workloads).items())
    write_table(pd.DataFrame(pending), output_root / "validation/run_status.csv")
    if not records:
        return
    complete = pd.DataFrame(records)
    trace_index = pd.DataFrame(traces)
    vehicle_index = pd.DataFrame(vehicle_rows)
    scaling = complete[complete.phase == "scalability"].copy()
    difficulty = complete[complete.phase == "time_window_difficulty"].copy()
    difficulty = pd.concat([scaling[scaling.n_orders == 1000].assign(phase="time_window_difficulty"), difficulty], ignore_index=True)
    ablation = pd.concat([scaling[(scaling.n_orders == 1000) & (scaling.algorithm == "GA")].assign(phase="mutation_ablation"),
                          complete[complete.phase == "mutation_ablation"]], ignore_index=True)
    for name, raw in (("scalability", scaling), ("time_window_difficulty", difficulty), ("mutation_ablation", ablation)):
        if raw.empty:
            continue
        raw["feasible"] = raw["feasible"].fillna(False).astype(bool) & raw.status.eq("complete")
        greedy = raw[raw.feasible & raw.algorithm.str.startswith("Greedy")]
        if name == "mutation_ablation":
            greedy = scaling[scaling.feasible & scaling.algorithm.str.startswith("Greedy") & (scaling.status == "complete")]
        baseline = greedy.groupby("instance_id").vehicles_used.min()
        raw["best_greedy_fleet"] = raw.instance_id.map(baseline)
        raw["fleet_reduction_pct"] = (100 * (raw.best_greedy_fleet - raw.vehicles_used) / raw.best_greedy_fleet).where(raw.feasible)
        raw["fleet_reduction_vs_lpt_pct"] = (100 * (raw["lpt_reference_fleet"] - raw.vehicles_used) / raw["lpt_reference_fleet"]).where(raw.feasible)
        folder = output_root / ("validation/mutation_ablation" if name == "mutation_ablation" else name)
        write_table(raw, folder / "raw_results.csv")
        valid_budget = raw[raw.status == "complete"]
        write_table(summarize(valid_budget, ["n_orders", "difficulty", "algorithm", "decoder"]), folder / "summary_results.csv")
        ids = set(raw.run_id)
        if not trace_index.empty:
            write_table(trace_index[trace_index.run_id.isin(ids)], folder / "convergence_history.csv")
        if not vehicle_index.empty and name != "mutation_ablation":
            write_table(vehicle_index[vehicle_index.run_id.isin(ids)], folder / "vehicle_workloads.csv")


def run_experiments(backend="native", export_only=False, output_root=RESULTS):
    manifest_path = RESULTS / "validation/validation_report.csv"
    manifest = pd.read_csv(manifest_path)
    if len(manifest) != 45 or not (manifest.reproducible & manifest.feasible).all():
        raise ValueError("Generate and validate all 45 distinct instances first")
    jobs = benchmark_jobs(manifest)
    fingerprint = {}
    for name in ("ga.py", "decoder.py", "benchmark_decoder.c", "benchmark.py", "data.py", "native_decoder.py"):
        path = Path(__file__).with_name(name)
        fingerprint[f"scheduler/{name}"] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    for name in ("synthetic/benchmark_instances.py", "synthetic/validate_instance.py"):
        fingerprint[name] = hashlib.sha256((REPO_ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    config = {"ga": asdict(GA_CONFIG), "max_runtime_sec": MAX_RUNTIME_SEC, "backend": backend,
              "algorithm_seeds": ALGORITHM_SEEDS, "python": platform.python_version(),
              "os": platform.platform(), "source_sha256": fingerprint,
              "manifest_sha256": hashlib.sha256(manifest_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
    payload = json.dumps(config, sort_keys=True)
    database = Path(output_root) / "validation/benchmark_checkpoint.sqlite3"
    output_root = database.parent.parent
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE IF NOT EXISTS settings (payload TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS runs
                   (run_id TEXT PRIMARY KEY, status TEXT, job TEXT, result TEXT, trace TEXT, workloads TEXT)""")
        current = db.execute("SELECT payload FROM settings").fetchone()
        if current is None:
            db.execute("INSERT INTO settings VALUES (?)", (payload,))
        elif current[0] != payload and not export_only:
            raise ValueError("The checkpoint belongs to different code, data, or settings")
        if export_only:
            export_results(db, output_root)
            return

        db.executemany("INSERT OR IGNORE INTO runs VALUES (?, 'pending', ?, NULL, NULL, NULL)",
                       [(job["run_id"], json.dumps(job)) for job in jobs])
        db.commit()
        (output_root / "validation/benchmark_config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        library = build_decoder(REPO_ROOT / "cache/benchmark") if backend == "native" else None
        completed = {row[0] for row in db.execute("SELECT run_id FROM runs WHERE status IN ('complete', 'budget_limit')")}
        last_instance = None
        previous_phase = None
        instance = None
        try:
            for i, job in enumerate(jobs, 1):
                if job["run_id"] in completed:
                    continue
                if job["phase"] != previous_phase:
                    if previous_phase is not None:
                        export_results(db, output_root)
                    print(f"Phase: {job['phase']} ({i}/{len(jobs)})", flush=True)
                    previous_phase = job["phase"]
                if job["instance_id"] != last_instance:
                    print(f"  {i}/{len(jobs)} {job['instance_id']}", flush=True)
                    instance = load_instance(REPO_ROOT / job["path"])
                    reference = pd.read_csv(instance.path / "reference_schedule.csv")
                    validate_instance(instance.orders, instance.vehicles, reference, instance.travel, instance.config)
                    initial = _seed_chromosomes(instance)
                    last_instance = job["instance_id"]
                db.execute("UPDATE runs SET status='running' WHERE run_id=?", (job["run_id"],))
                db.commit()
                try:
                    record, trace, workloads = run_one(instance, job, backend, library, initial)
                except Exception:
                    db.execute("UPDATE runs SET status='failed' WHERE run_id=?", (job["run_id"],))
                    db.commit()
                    raise
                record["lpt_reference_fleet"] = instance.config["reference_fleet_usage"]
                db.execute("UPDATE runs SET status=?, result=?, trace=?, workloads=? WHERE run_id=?",
                           (record["status"], json.dumps(record, allow_nan=False), trace.to_json(orient="records"),
                            json.dumps(workloads, allow_nan=False), job["run_id"]))
                db.commit()
        finally:
            export_results(db, output_root)
        counts = db.execute("SELECT status, COUNT(*) FROM runs GROUP BY status").fetchall()
        print(dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("native", "python"), default="native")
    parser.add_argument("--export-only", action="store_true")
    parser.add_argument("--output", type=Path, default=RESULTS)
    args = parser.parse_args()
    run_experiments(args.backend, args.export_only, args.output)


if __name__ == "__main__":
    main()
