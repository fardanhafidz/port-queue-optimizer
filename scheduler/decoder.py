"""Chromosome-to-schedule decoders.

The decoder owns vehicle assignment.  A chromosome is only a permutation of
order indices, exactly as described in the project document.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import Instance, Schedule

EPS = 1e-7


@dataclass(frozen=True)
class _SequenceResult:
    rows: tuple[tuple[int, float, float, float], ...]
    active: float
    finish: float


@dataclass(frozen=True)
class _Decoded:
    assignments: tuple[tuple[int, int, float, float, float], ...]
    unserved: tuple[int, ...]
    used_vehicles: tuple[int, ...]
    active_span: float
    makespan: float

    @property
    def fitness(self) -> tuple[int, int, int, float]:
        return (len(self.unserved), 0, len(self.used_vehicles), float(self.active_span))


def _evaluate_sequence(
    instance: Instance,
    sequence: list[int] | tuple[int, ...],
    vehicle: int,
) -> _SequenceResult | None:
    """Evaluate one fixed trip sequence on one vehicle.

    Waiting at a customer is allowed.  The departure time is chosen as late as
    possible while still reaching ``tw_earliest``; this avoids idle time inside
    the active span without changing the service start.
    """
    if not sequence:
        return _SequenceResult((), 0.0, float(instance.shift_start[vehicle]))

    clock = float(instance.shift_start[vehicle])
    first_start: float | None = None
    rows: list[tuple[int, float, float, float]] = []

    for idx in sequence:
        start = max(
            clock,
            instance.tw_earliest[idx] - instance.loading[idx] - instance.outbound[idx],
        )
        arrival = start + instance.loading[idx] + instance.outbound[idx]
        service_start = max(arrival, instance.tw_earliest[idx])
        finish = (
            service_start
            + instance.service[idx]
            + instance.inbound[idx]
            + instance.return_handling[idx]
        )
        if service_start > instance.tw_latest[idx] + EPS:
            return None
        if finish > instance.shift_end[vehicle] + EPS:
            return None
        if first_start is None:
            first_start = start
        rows.append((idx, start, service_start, finish))
        clock = finish

    return _SequenceResult(tuple(rows), float(clock - first_start), float(clock))


def _validate_chromosome(instance: Instance, chromosome: tuple[int, ...] | list[int]) -> None:
    if len(chromosome) != instance.n_orders:
        raise ValueError(
            f"chromosome length {len(chromosome)} != {instance.n_orders} orders"
        )
    if len(set(chromosome)) != len(chromosome):
        raise ValueError("chromosome contains duplicate order indices")
    if min(chromosome) < 0 or max(chromosome) >= instance.n_orders:
        raise ValueError("chromosome contains out-of-range order indices")


def _append_core(
    instance: Instance,
    chromosome: tuple[int, ...] | list[int],
) -> _Decoded:
    _validate_chromosome(instance, chromosome)

    n_vehicles = instance.n_vehicles
    available = instance.shift_start.astype(float).copy()
    first_start = np.full(n_vehicles, np.nan, dtype=float)
    last_finish = np.zeros(n_vehicles, dtype=float)
    used = np.zeros(n_vehicles, dtype=bool)
    unserved: list[int] = []
    assignments: list[tuple[int, int, float, float, float]] = []

    for order in chromosome:
        best_key: tuple[float, float, int] | None = None
        best: tuple[int, float, float, float] | None = None

        # Existing vehicles first: opening a new truck is a last resort.
        for only_used in (True, False):
            for vehicle in range(n_vehicles):
                if used[vehicle] != only_used:
                    continue
                start = max(
                    available[vehicle],
                    instance.tw_earliest[order]
                    - instance.loading[order]
                    - instance.outbound[order],
                )
                arrival = start + instance.loading[order] + instance.outbound[order]
                service_start = max(arrival, instance.tw_earliest[order])
                finish = (
                    service_start
                    + instance.service[order]
                    + instance.inbound[order]
                    + instance.return_handling[order]
                )
                if service_start > instance.tw_latest[order] + EPS:
                    continue
                if finish > instance.shift_end[vehicle] + EPS:
                    continue
                key = (finish, start, vehicle)
                if best_key is None or key < best_key:
                    best_key = key
                    best = (vehicle, start, service_start, finish)
            if best is not None:
                break

        if best is None:
            unserved.append(order)
            continue

        vehicle, start, service_start, finish = best
        if not used[vehicle]:
            used[vehicle] = True
            first_start[vehicle] = start
        available[vehicle] = finish
        last_finish[vehicle] = finish
        assignments.append((order, vehicle, start, service_start, finish))

    used_vehicles = tuple(int(v) for v in np.flatnonzero(used))
    active_span = float(
        sum(last_finish[v] - first_start[v] for v in used_vehicles)
    )
    makespan = float(max((last_finish[v] for v in used_vehicles), default=0.0))
    return _Decoded(
        assignments=tuple(assignments),
        unserved=tuple(unserved),
        used_vehicles=used_vehicles,
        active_span=active_span,
        makespan=makespan,
    )


def _insertion_core(
    instance: Instance,
    chromosome: tuple[int, ...] | list[int],
) -> _Decoded:
    _validate_chromosome(instance, chromosome)

    n_vehicles = instance.n_vehicles
    sequences: list[list[int]] = [[] for _ in range(n_vehicles)]
    used = np.zeros(n_vehicles, dtype=bool)
    unserved: list[int] = []

    for order in chromosome:
        best_key: tuple[float, float, int, int] | None = None
        best: tuple[int, list[int]] | None = None

        # Existing vehicles: consider every insertion position.
        for vehicle in range(n_vehicles):
            if not used[vehicle]:
                continue
            sequence = sequences[vehicle]
            for position in range(len(sequence) + 1):
                candidate = sequence[:position] + [order] + sequence[position:]
                result = _evaluate_sequence(instance, candidate, vehicle)
                if result is None:
                    continue
                key = (result.active, result.finish, vehicle, position)
                if best_key is None or key < best_key:
                    best_key = key
                    best = (vehicle, candidate)

        # No existing vehicle can take it: open one unused vehicle.
        if best is None:
            for vehicle in range(n_vehicles):
                if used[vehicle]:
                    continue
                candidate = [order]
                result = _evaluate_sequence(instance, candidate, vehicle)
                if result is None:
                    continue
                key = (result.active, result.finish, vehicle, -1)
                if best_key is None or key < best_key:
                    best_key = key
                    best = (vehicle, candidate)

        if best is None:
            unserved.append(order)
            continue

        vehicle, candidate = best
        sequences[vehicle] = candidate
        used[vehicle] = True

    assignments: list[tuple[int, int, float, float, float]] = []
    used_vehicles: list[int] = []
    active_span = 0.0
    makespan = 0.0
    for vehicle in range(n_vehicles):
        if not used[vehicle]:
            continue
        result = _evaluate_sequence(instance, sequences[vehicle], vehicle)
        if result is None:
            # Should be impossible: every accepted insertion was checked.
            raise RuntimeError("internal decoder inconsistency")
        used_vehicles.append(vehicle)
        active_span += result.active
        makespan = max(makespan, result.finish)
        for order, start, service_start, finish in result.rows:
            assignments.append((order, vehicle, start, service_start, finish))

    return _Decoded(
        assignments=tuple(assignments),
        unserved=tuple(unserved),
        used_vehicles=tuple(used_vehicles),
        active_span=float(active_span),
        makespan=float(makespan),
    )


def _to_schedule(instance: Instance, decoded: _Decoded) -> Schedule:
    rows = pd.DataFrame(
        [
            (
                instance.order_ids[order],
                instance.vehicle_ids[vehicle],
                start,
                service_start,
                finish,
            )
            for order, vehicle, start, service_start, finish in decoded.assignments
        ],
        columns=(
            "order_id",
            "vehicle_id",
            "start_min",
            "service_start_min",
            "finish_min",
        ),
    )
    if not rows.empty:
        rows = rows.sort_values(["vehicle_id", "start_min"], kind="stable").reset_index(
            drop=True
        )

    return Schedule(
        rows=rows,
        unserved=tuple(instance.order_ids[i] for i in decoded.unserved),
        vehicles_used=tuple(instance.vehicle_ids[v] for v in decoded.used_vehicles),
        active_span=decoded.active_span,
        makespan=decoded.makespan,
    )


def decode_append(
    instance: Instance,
    chromosome: tuple[int, ...] | list[int],
) -> Schedule:
    """Greedy append decoder.

    Orders are processed in chromosome order.  An order is appended to the
    existing vehicle that can finish it earliest; only when no existing vehicle
    is feasible is a new vehicle opened.  This matches the decoder rule in the
    project document and is the fast decoder used inside the GA.
    """
    return _to_schedule(instance, _append_core(instance, chromosome))


def decode_insertion(
    instance: Instance,
    chromosome: tuple[int, ...] | list[int],
) -> Schedule:
    """Insertion decoder.

    For every order, try every insertion position on every used vehicle and
    keep the feasible insertion with the smallest resulting active span.  Open
    a new vehicle only if no used vehicle can accept the order.  This is slower
    than :func:`decode_append` but much less likely to waste a vehicle.
    """
    return _to_schedule(instance, _insertion_core(instance, chromosome))


def decode_fitness(
    instance: Instance,
    chromosome: tuple[int, ...] | list[int],
    mode: str = "append",
) -> tuple[int, int, int, float]:
    """Return ``(U, V, F1, F2)`` without materialising a pandas schedule."""
    if mode == "append":
        return _append_core(instance, chromosome).fitness
    if mode == "insertion":
        return _insertion_core(instance, chromosome).fitness
    raise ValueError(f"unknown decoder mode: {mode!r}")


def decode(
    instance: Instance,
    chromosome: tuple[int, ...] | list[int],
    mode: str = "append",
) -> Schedule:
    if mode == "append":
        return decode_append(instance, chromosome)
    if mode == "insertion":
        return decode_insertion(instance, chromosome)
    raise ValueError(f"unknown decoder mode: {mode!r}")
