"""Generate and validate the seeded TL1 benchmark instances."""

from __future__ import annotations

import hashlib
import heapq
import io
import json
from math import ceil
from pathlib import Path

import numpy as np
import pandas as pd

from scheduler.data import ORDER_COLUMNS, REPO_ROOT, SCHEDULE_COLUMNS, load_instance
from synthetic.validate_instance import validate_instance

DATASET_SEEDS = (42, 123, 456, 789, 2026)
ORDER_SIZES = {100: "baseline_100", 250: "medium_250", 500: "large_500",
               750: "large_750", 1000: "large_1000"}
DIFFICULTIES = {"D1": (None, 0.0), "D2": (120, 0.5), "D3": (60, 0.75),
                "D4": (30, 0.75), "D5": (30, 1.0)}
BASE = REPO_ROOT / "synthetic/instances/benchmark"
PREP = REPO_ROOT / "preprocessing/hasil_preprocessing"
REFINED = PREP / "traffic_refined"
TRAVEL_COLUMNS = ("outbound_travel_min", "inbound_travel_min")
PARAMETERS = {
    "planning_horizon_min": 540, "loading_min": 15, "service_min": 15,
    "return_handling_min": 10, "time_window_width_min": 60,
    "time_window_coverage": 0.75, "random_idle_cap_min": 10,
    "fleet_strategy": "workload lower bound, LPT feasibility, one spare",
    "customer_sampling": "uniform with replacement",
}


def normalized_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_sources():
    historical = json.loads((BASE.parent / "traffic_refined/baseline_100/scenario_config.json").read_text(encoding="utf-8"))
    parameter_path = PREP / "daily_drayage_parameters.json"
    parameter_data = json.loads(parameter_path.read_text(encoding="utf-8"))
    parameter_values = {**parameter_data["benchmark_inspired"], **parameter_data["local_assumptions"]}
    for name, value in PARAMETERS.items():
        if name != "customer_sampling" and historical[name] != value:
            raise ValueError(f"Historical TL1 parameter differs: {name}")
        if name in parameter_values and parameter_values[name] != value:
            raise ValueError(f"Daily Drayage parameter differs: {name}")
    travel_path = REFINED / "travel_data.csv"
    osm = json.loads((REFINED / "preprocessing_config.json").read_text(encoding="utf-8"))
    sources = {"travel_data_sha256": normalized_hash(travel_path),
               "parameters_sha256": normalized_hash(parameter_path)}
    if (osm["scenario"], osm["csv_travel_time_unit"], parameter_data["time_unit"]) != ("TL1", "minute", "minute"):
        raise ValueError("Expected TL1 travel and parameters in minutes")
    if sources != historical["sources"] or sources["travel_data_sha256"] != osm["sha256"]["travel_data.csv"]:
        raise ValueError("Source checksums do not match historical TL1 configuration")
    travel = pd.read_csv(travel_path)
    if travel["customer_id"].isna().any() or not travel["customer_id"].is_unique:
        raise ValueError("Invalid customer IDs in travel")
    if not np.isfinite(travel[list(TRAVEL_COLUMNS)]).all().all() or not travel[list(TRAVEL_COLUMNS)].gt(0).all().all():
        raise ValueError("Invalid travel time")
    metadata = {key: historical[key] for key in ("depot_node", "scenario", "routing_weight",
                "travel_data_path", "road_graph_path", "traffic_light_enabled")}
    return travel, dict(metadata, sources=sources)


def reference_schedule(orders, rng, horizon, idle_cap):
    """Apply the notebook's LPT rule using a heap ordered by load and truck ID."""
    ranked = list(orders.sort_values(["trip_duration_min", "order_id"], ascending=[False, True]).itertuples(index=False))
    lower = ceil(orders["trip_duration_min"].sum() / horizon)
    if not 1 <= lower <= len(orders) or ranked[0].trip_duration_min > horizon:
        raise ValueError("Trips must fit in the shift")
    for count in range(lower, len(orders) + 1):
        trips = [[] for _ in range(count)]
        heap = [(0.0, truck) for truck in range(count)]
        for trip in ranked:
            load, truck = heap[0]
            trips[truck].append(trip)
            heapq.heapreplace(heap, (load + trip.trip_duration_min, truck))
        if max(load for load, _ in heap) <= horizon:
            break
    else:
        raise ValueError("LPT could not build a reference schedule")
    loads = dict((truck, load) for load, truck in heap)
    ids = [f"V{truck + 1:03d}" for truck in range(count + 1)]
    vehicles = pd.DataFrame({"vehicle_id": ids, "shift_start_min": 0, "shift_end_min": horizon})
    rows = []
    for truck, sequence in enumerate(trips):
        clock, slack = 0.0, horizon - loads[truck]
        for position, trip in enumerate(sequence):
            if position:
                gap = rng.uniform(0, min(idle_cap, slack))
                clock += gap
                slack -= gap
            service = clock + trip.loading_min + trip.outbound_travel_min
            finish = clock + trip.trip_duration_min
            rows.append((trip.order_id, ids[truck], clock, service, finish))
            clock = finish
    return vehicles, pd.DataFrame(rows, columns=SCHEDULE_COLUMNS), lower, count


def build_demand(travel, n, seed):
    sampling, idle, windows, shuffle = (np.random.default_rng(stream) for stream in np.random.SeedSequence(seed).spawn(4))
    source = travel.iloc[sampling.integers(len(travel), size=n)]
    orders = source[["customer_id", *TRAVEL_COLUMNS]].reset_index(drop=True)
    orders.insert(0, "order_id", [f"O{i:04d}" for i in range(1, n + 1)])
    service_columns = ["loading_min", "service_min", "return_handling_min"]
    for column in service_columns:
        orders[column] = PARAMETERS[column]
    orders["trip_duration_min"] = orders[[*TRAVEL_COLUMNS, *service_columns]].sum(axis=1)
    vehicles, schedule, lower, lpt = reference_schedule(
        orders, idle, PARAMETERS["planning_horizon_min"], PARAMETERS["random_idle_cap_min"]
    )
    return orders, vehicles, schedule, lower, lpt, windows.permutation(n), windows.random(n), shuffle.permutation(n)


def build_instance(demand, source, n, seed, scenario):
    orders, vehicles, schedule, lower, lpt, priority, quantile, shuffle = demand
    orders = orders.copy()
    horizon = PARAMETERS["planning_horizon_min"]
    width, coverage = DIFFICULTIES[scenario]
    restricted = priority[:round(n * coverage)]
    starts = orders["order_id"].map(schedule.set_index("order_id")["service_start_min"]).to_numpy()[restricted]
    orders["tw_earliest_min"], orders["tw_latest_min"] = 0.0, float(horizon)
    if width is not None:
        low, high = np.maximum(0, starts - width), np.minimum(starts, horizon - width)
        earliest = low + quantile[restricted] * (high - low)
        orders.loc[restricted, "tw_earliest_min"] = earliest
        orders.loc[restricted, "tw_latest_min"] = earliest + width

    family = "scalability" if scenario == "D3" else "time_window_difficulty"
    name = f"{ORDER_SIZES[n]}_seed_{seed}" + ("" if scenario == "D3" else f"_{scenario}")
    config = {**PARAMETERS, **source, "time_unit": "minute", "instance_id": name,
              "dataset_seed": seed, "seed": seed, "n_orders": n, "difficulty": scenario,
              "time_window_width_min": width, "time_window_coverage": coverage,
              "fleet_lower_bound": lower, "reference_fleet_usage": lpt, "vehicles_available": len(vehicles)}
    frames = {"orders.csv": orders.iloc[shuffle][list(ORDER_COLUMNS)],
              "vehicles.csv": vehicles, "reference_schedule.csv": schedule}
    files = {name: frame.to_csv(index=False, float_format="%.9f", lineterminator="\n")
             for name, frame in frames.items()}
    files["instance_config.json"] = json.dumps(config, indent=2) + "\n"
    return BASE / family / ORDER_SIZES[n] / name, files


def validate_grid():
    travel, metadata = load_sources()
    rows = []
    for n in ORDER_SIZES:
        for seed in DATASET_SEEDS:
            demand = build_demand(travel, n, seed)
            reproduced = build_demand(travel, n, seed)
            restricted_ids = {}
            for scenario in DIFFICULTIES if n == 1000 else ("D3",):
                folder, files = build_instance(demand, metadata, n, seed, scenario)
                if (folder, files) != build_instance(reproduced, metadata, n, seed, scenario):
                    raise ValueError(f"Nonreproducible instance: {folder}")
                orders, vehicles, schedule = [pd.read_csv(io.StringIO(files[name])) for name in
                                               ("orders.csv", "vehicles.csv", "reference_schedule.csv")]
                if any(frame.isna().any().any() for frame in (orders, vehicles, schedule)):
                    raise ValueError(f"Missing data: {folder}")
                config = json.loads(files["instance_config.json"])
                stats = validate_instance(orders, vehicles, schedule, travel, config)
                if stats["reference_vehicles_used"] != config["reference_fleet_usage"] or len(vehicles) != stats["reference_vehicles_used"] + 1:
                    raise ValueError(f"Invalid available fleet: {folder}")
                restricted_ids[scenario] = set(orders.loc[orders["tw_latest_min"] - orders["tw_earliest_min"] < 540, "order_id"])
                folder.mkdir(parents=True, exist_ok=True)
                for name, body in files.items():
                    path = folder / name
                    if path.exists():
                        if path.read_text(encoding="utf-8") != body:
                            raise ValueError(f"Saved instance differs from regeneration: {path}")
                    else:
                        path.write_text(body, encoding="utf-8", newline="\n")
                reloaded = load_instance(folder)
                stats = validate_instance(reloaded.orders, reloaded.vehicles,
                                          pd.read_csv(folder / "reference_schedule.csv"), reloaded.travel, reloaded.config)
                rows.append({
                    "instance_id": folder.name, "path": folder.relative_to(REPO_ROOT).as_posix(),
                    "n_orders": n, "dataset_seed": seed, "difficulty": scenario,
                    "time_window_width_min": config["time_window_width_min"],
                    "time_window_coverage": config["time_window_coverage"],
                    "reference_idle_min": max(0, stats["reference_active_span_min"] - stats["workload_min"]),
                    "reproducible": True, **stats,
                })
            if n == 1000 and not (restricted_ids["D1"] <= restricted_ids["D2"] <=
                                  restricted_ids["D3"] == restricted_ids["D4"] <= restricted_ids["D5"]):
                raise ValueError(f"Restricted orders are not nested for seed {seed}")
    result = pd.DataFrame(rows)
    path = REPO_ROOT / "results/validation/validation_report.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(path, index=False)
    return result


if __name__ == "__main__":
    validation = validate_grid()
    print(f"Validated and reproduced {len(validation)} unique instances.")
