"""Instance loading and schedule representation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
from typing import Any

import numpy as np
import pandas as pd

from synthetic.validate_instance import validate_instance

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TRAVEL_PATH = (
    REPO_ROOT / "preprocessing" / "hasil_preprocessing" / "travel_data.csv"
)

ORDER_COLUMNS = (
    "order_id",
    "customer_id",
    "outbound_travel_min",
    "inbound_travel_min",
    "loading_min",
    "service_min",
    "return_handling_min",
    "trip_duration_min",
    "tw_earliest_min",
    "tw_latest_min",
)
VEHICLE_COLUMNS = ("vehicle_id", "shift_start_min", "shift_end_min")
SCHEDULE_COLUMNS = (
    "order_id",
    "vehicle_id",
    "start_min",
    "service_start_min",
    "finish_min",
)


@dataclass
class Instance:
    """One scheduling instance plus its source tables."""

    name: str
    path: Path
    orders: pd.DataFrame
    vehicles: pd.DataFrame
    config: dict[str, Any]
    travel: pd.DataFrame

    # Numeric arrays used by the decoders.  Index order matches orders rows.
    order_ids: tuple[str, ...] = field(init=False)
    order_index: dict[str, int] = field(init=False)
    customer_ids: tuple[str, ...] = field(init=False)
    outbound: np.ndarray = field(init=False)
    inbound: np.ndarray = field(init=False)
    loading: np.ndarray = field(init=False)
    service: np.ndarray = field(init=False)
    return_handling: np.ndarray = field(init=False)
    trip_duration: np.ndarray = field(init=False)
    tw_earliest: np.ndarray = field(init=False)
    tw_latest: np.ndarray = field(init=False)

    vehicle_ids: tuple[str, ...] = field(init=False)
    shift_start: np.ndarray = field(init=False)
    shift_end: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        missing = [c for c in ORDER_COLUMNS if c not in self.orders.columns]
        if missing:
            raise ValueError(f"{self.path}/orders.csv missing columns: {missing}")
        missing = [c for c in VEHICLE_COLUMNS if c not in self.vehicles.columns]
        if missing:
            raise ValueError(f"{self.path}/vehicles.csv missing columns: {missing}")

        self.order_ids = tuple(self.orders["order_id"].astype(str))
        self.order_index = {oid: i for i, oid in enumerate(self.order_ids)}
        if len(self.order_index) != len(self.order_ids):
            raise ValueError("order_id must be unique")
        self.customer_ids = tuple(self.orders["customer_id"].astype(str))
        self.outbound = self.orders["outbound_travel_min"].to_numpy(dtype=float)
        self.inbound = self.orders["inbound_travel_min"].to_numpy(dtype=float)
        self.loading = self.orders["loading_min"].to_numpy(dtype=float)
        self.service = self.orders["service_min"].to_numpy(dtype=float)
        self.return_handling = self.orders["return_handling_min"].to_numpy(dtype=float)
        self.trip_duration = self.orders["trip_duration_min"].to_numpy(dtype=float)
        self.tw_earliest = self.orders["tw_earliest_min"].to_numpy(dtype=float)
        self.tw_latest = self.orders["tw_latest_min"].to_numpy(dtype=float)

        self.vehicle_ids = tuple(self.vehicles["vehicle_id"].astype(str))
        if len(set(self.vehicle_ids)) != len(self.vehicle_ids):
            raise ValueError("vehicle_id must be unique")
        self.shift_start = self.vehicles["shift_start_min"].to_numpy(dtype=float)
        self.shift_end = self.vehicles["shift_end_min"].to_numpy(dtype=float)

    @property
    def n_orders(self) -> int:
        return len(self.order_ids)

    @property
    def n_vehicles(self) -> int:
        return len(self.vehicle_ids)

    @property
    def horizon(self) -> float:
        return float(self.config["planning_horizon_min"])

    def customer_row(self, customer_id: str) -> pd.Series:
        rows = self.travel.loc[self.travel["customer_id"] == customer_id]
        if len(rows) != 1:
            raise KeyError(f"customer {customer_id!r} not found exactly once")
        return rows.iloc[0]

    def order_frame(self, order_id: str) -> pd.Series:
        return self.orders.iloc[self.order_index[str(order_id)]]


@dataclass
class Schedule:
    """A decoded schedule.  Unserved orders are kept outside ``rows``."""

    rows: pd.DataFrame
    unserved: tuple[str, ...]
    vehicles_used: tuple[str, ...]
    active_span: float
    makespan: float

    @property
    def n_unserved(self) -> int:
        return len(self.unserved)

    @property
    def n_vehicles(self) -> int:
        return len(self.vehicles_used)

    @property
    def fitness(self) -> tuple[int, int, int, float]:
        # (unserved orders, constraint violations, vehicles used, active time)
        return (self.n_unserved, 0, self.n_vehicles, float(self.active_span))

    def to_csv(self, path: str | Path) -> None:
        self.rows.to_csv(path, index=False, float_format="%.9f")


def load_instance(
    instance_path: str | Path,
    travel_path: str | Path = DEFAULT_TRAVEL_PATH,
) -> Instance:
    """Load one ``orders.csv`` / ``vehicles.csv`` / ``scenario_config.json`` set."""
    path = Path(instance_path)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"instance directory not found: {path}")

    orders = pd.read_csv(path / "orders.csv")
    vehicles = pd.read_csv(path / "vehicles.csv")
    config = json.loads((path / "scenario_config.json").read_text(encoding="utf-8"))
    travel = pd.read_csv(travel_path)
    return Instance(
        name=str(config.get("instance_id", path.name)),
        path=path,
        orders=orders,
        vehicles=vehicles,
        config=config,
        travel=travel,
    )


def validate_schedule(instance: Instance, schedule: Schedule) -> dict[str, Any]:
    """Run the independent instance validator on a complete schedule."""
    if schedule.unserved:
        raise ValueError(
            "cannot validate an incomplete schedule; unserved orders: "
            + ", ".join(schedule.unserved)
        )
    schedule_frame = schedule.rows[list(SCHEDULE_COLUMNS)].copy()
    return validate_instance(
        instance.orders,
        instance.vehicles,
        schedule_frame,
        instance.travel,
        instance.config,
    )
