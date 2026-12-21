"""Periksa instance dan jadwal acuan tanpa menjalankan generator."""

from math import ceil, isfinite

import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_instance(orders, vehicles, schedule, travel, config):
    """Validasi tabel yang dibaca dari CSV, lalu kembalikan statistik jadwal."""
    tolerance = 1e-7
    horizon = config["planning_horizon_min"]
    require(isfinite(horizon) and horizon > 0, "Horizon harus positif dan finite.")
    require(len(orders) == config["n_orders"] > 0, "Jumlah order tidak sesuai konfigurasi.")
    require(len(vehicles) == config["vehicles_available"] > 0, "Jumlah kendaraan tidak sesuai konfigurasi.")
    for ids in [orders["order_id"], travel["customer_id"], vehicles["vehicle_id"]]:
        require(ids.notna().all() and ids.is_unique, f"{ids.name} harus terisi dan unik.")
    require(orders["customer_id"].isin(travel["customer_id"]).all(), "Ada pelanggan yang tidak terdaftar.")

    travel_columns = ["outbound_travel_min", "inbound_travel_min"]
    service_columns = ["loading_min", "service_min", "return_handling_min"]
    duration_columns = travel_columns + service_columns
    window_columns = ["tw_earliest_min", "tw_latest_min"]
    order_numbers = orders[duration_columns + window_columns + ["trip_duration_min"]]
    require(np.isfinite(order_numbers.to_numpy(dtype=float)).all(), "Waktu order harus finite.")
    require(order_numbers.ge(0).all().all(), "Waktu order harus nonnegatif.")
    source_times = travel.set_index("customer_id").loc[orders["customer_id"], travel_columns]
    require(
        np.allclose(orders[travel_columns], source_times, rtol=0, atol=tolerance),
        "Waktu order berbeda dari travel_data.csv.",
    )
    for column in service_columns:
        require(np.allclose(orders[column], config[column], rtol=0, atol=tolerance), f"{column} berbeda dari konfigurasi.")

    trip_duration = orders["trip_duration_min"]
    require(
        trip_duration.gt(0).all()
        and np.allclose(trip_duration, orders[duration_columns].sum(axis=1), rtol=0, atol=tolerance),
        "Durasi trip tidak sama dengan total loading, perjalanan, layanan, dan return handling.",
    )
    earliest, latest = (orders[column] for column in window_columns)
    require((earliest <= latest).all() and (latest <= horizon + tolerance).all(), "Time window di luar horizon atau terbalik.")
    widths = latest - earliest
    full_window = np.isclose(earliest, 0, rtol=0, atol=tolerance) & np.isclose(latest, horizon, rtol=0, atol=tolerance)
    restricted = widths[~full_window]
    width = config["time_window_width_min"]
    require(
        len(restricted) == round(len(orders) * config["time_window_coverage"])
        and (not len(restricted) or (width is not None and np.isclose(restricted, width, rtol=0, atol=tolerance).all())),
        "Lebar atau coverage time window berbeda dari konfigurasi.",
    )
    require(vehicles["shift_start_min"].eq(0).all() and vehicles["shift_end_min"].eq(horizon).all(), "Shift kendaraan tidak sesuai horizon.")
    lower_bound = ceil(trip_duration.sum() / horizon)
    require(lower_bound == config["fleet_lower_bound"] <= len(vehicles), "Lower bound armada tidak konsisten.")
    require(schedule["order_id"].is_unique and set(schedule["order_id"]) == set(orders["order_id"]), "Jadwal harus melayani setiap order tepat sekali.")
    require(schedule["vehicle_id"].isin(vehicles["vehicle_id"]).all(), "Jadwal memakai kendaraan yang tidak tersedia.")

    times = ["start_min", "service_start_min", "finish_min"]
    require(np.isfinite(schedule[times].to_numpy(dtype=float)).all(), "Waktu jadwal harus finite.")
    timeline = schedule.merge(orders, on="order_id", validate="one_to_one").merge(
        vehicles, on="vehicle_id", validate="many_to_one"
    )
    arrival = timeline["start_min"] + timeline["loading_min"] + timeline["outbound_travel_min"]
    service_start = timeline["service_start_min"]
    require((service_start >= arrival - tolerance).all(), "Layanan dimulai sebelum kendaraan tiba.")
    require(
        service_start.ge(timeline["tw_earliest_min"] - tolerance).all()
        and service_start.le(timeline["tw_latest_min"] + tolerance).all(),
        "Ada awal pelayanan di luar hard time window.",
    )
    finish = service_start + timeline[["service_min", "inbound_travel_min", "return_handling_min"]].sum(axis=1)
    require(np.allclose(timeline["finish_min"], finish, rtol=0, atol=tolerance), "Waktu selesai tidak mencakup pulang dan return handling.")
    require(
        timeline["start_min"].ge(timeline["shift_start_min"] - tolerance).all()
        and timeline["finish_min"].le(timeline["shift_end_min"] + tolerance).all(),
        "Ada perjalanan di luar shift.",
    )
    chronological = timeline.sort_values(["vehicle_id", "start_min"])
    previous_finish = chronological.groupby("vehicle_id")["finish_min"].shift()
    require(not chronological["start_min"].lt(previous_finish - tolerance).any(), "Ada trip yang bertumpuk pada kendaraan yang sama.")

    spans = timeline.groupby("vehicle_id").agg(first=("start_min", "min"), last=("finish_min", "max"))
    return {
        "n_orders": len(orders),
        "unique_customers": int(orders["customer_id"].nunique()),
        "workload_min": float(trip_duration.sum()),
        "trip_min": float(trip_duration.min()),
        "trip_mean": float(trip_duration.mean()),
        "trip_max": float(trip_duration.max()),
        "fleet_lower_bound": lower_bound,
        "vehicles_available": len(vehicles),
        "reference_vehicles_used": len(spans),
        "reference_makespan_min": float(timeline["finish_min"].max()),
        "reference_active_span_min": float((spans["last"] - spans["first"]).sum()),
        "restricted_orders": int((~full_window).sum()),
        "feasible": True,
    }
