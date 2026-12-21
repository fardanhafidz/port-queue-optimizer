"""From-scratch genetic algorithm for the drayage scheduling instances."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Iterable

import numpy as np
import pandas as pd

from .data import Instance, Schedule
from .decoder import decode, decode_fitness


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 100
    generations: int = 200
    tournament_size: int = 3
    crossover_probability: float = 0.9
    mutation_probability: float = 0.1
    elitism: int = 2
    patience: int = 50
    mutation_swaps: int = 1


@dataclass
class GAResult:
    seed: int
    best_chromosome: tuple[int, ...]
    best_schedule: Schedule
    history: pd.DataFrame
    generations_run: int
    unique_evaluations: int


def _seed_chromosomes(instance: Instance) -> list[tuple[int, ...]]:
    """Deterministic heuristic permutations used to seed the population."""
    orders = instance.orders
    order_index = instance.order_index
    sort_specs = [
        (["trip_duration_min", "order_id"], [False, True]),  # LPT
        (["trip_duration_min", "order_id"], [True, True]),  # SPT
        (["tw_latest_min", "trip_duration_min", "order_id"], [True, True, True]),  # EDD
        (["tw_earliest_min", "trip_duration_min", "order_id"], [True, True, True]),
        (["outbound_travel_min", "tw_latest_min", "order_id"], [False, True, True]),
    ]
    seeds: list[tuple[int, ...]] = []
    for columns, ascending in sort_specs:
        ids = orders.sort_values(columns, ascending=ascending)["order_id"]
        seeds.append(tuple(order_index[oid] for oid in ids))

    slack = orders["tw_latest_min"] - orders["trip_duration_min"]
    ids = orders.assign(_slack=slack).sort_values(
        ["_slack", "tw_latest_min", "order_id"]
    )["order_id"]
    seeds.append(tuple(order_index[oid] for oid in ids))
    seeds.append(tuple(range(instance.n_orders)))
    return seeds


def initial_population(
    instance: Instance,
    size: int,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    if size < 1:
        raise ValueError("population size must be positive")
    n = instance.n_orders
    population: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()

    for chromosome in _seed_chromosomes(instance):
        if chromosome not in seen:
            population.append(chromosome)
            seen.add(chromosome)
        if len(population) >= size:
            return population

    # Fill with random permutations.  A modest number of retries avoids an
    # infinite loop for tiny n where all permutations may already be present.
    attempts = 0
    max_attempts = max(1000, size * 50)
    while len(population) < size and attempts < max_attempts:
        chromosome = tuple(int(x) for x in rng.permutation(n))
        attempts += 1
        if chromosome not in seen:
            population.append(chromosome)
            seen.add(chromosome)

    while len(population) < size:
        # If all permutations are already present, duplicates are harmless.
        population.append(population[len(population) % len(population)])
    return population


def order_crossover(
    parent_a: tuple[int, ...],
    parent_b: tuple[int, ...],
    rng: np.random.Generator,
) -> tuple[int, ...]:
    """Order Crossover (OX) for permutation chromosomes."""
    n = len(parent_a)
    if n < 2:
        return parent_a
    cut_a, cut_b = sorted(int(x) for x in rng.choice(n + 1, size=2, replace=False))
    child = [-1] * n
    child[cut_a:cut_b] = parent_a[cut_a:cut_b]
    copied = set(parent_a[cut_a:cut_b])
    fill = [gene for gene in parent_b if gene not in copied]
    positions = list(range(cut_b, n)) + list(range(0, cut_a))
    for position, gene in zip(positions, fill):
        child[position] = gene
    return tuple(child)


def swap_mutation(
    chromosome: tuple[int, ...],
    rng: np.random.Generator,
    swaps: int = 1,
) -> tuple[int, ...]:
    n = len(chromosome)
    if n < 2:
        return chromosome
    child = list(chromosome)
    for _ in range(swaps):
        a, b = (int(x) for x in rng.choice(n, size=2, replace=False))
        child[a], child[b] = child[b], child[a]
    return tuple(child)


def _tournament(
    population: list[tuple[int, ...]],
    fitnesses: list[tuple[int, int, int, float]],
    size: int,
    rng: np.random.Generator,
) -> tuple[int, ...]:
    indices = rng.integers(0, len(population), size=size)
    best_index = min(indices, key=lambda i: (fitnesses[int(i)], population[int(i)]))
    return population[int(best_index)]


def run_ga(
    instance: Instance,
    config: GAConfig,
    seed: int,
    mode: str = "append",
    *,
    fitness_evaluator=None,
    schedule_decoder=None,
    trace: bool = False,
    max_runtime_sec: float | None = None,
) -> GAResult:
    """Run one independent GA run and return the best decoded schedule."""
    if config.population_size < 1:
        raise ValueError("population_size must be positive")
    if config.generations < 0:
        raise ValueError("generations must be non-negative")
    if not 0.0 <= config.crossover_probability <= 1.0:
        raise ValueError("crossover_probability must be in [0, 1]")
    if not 0.0 <= config.mutation_probability <= 1.0:
        raise ValueError("mutation_probability must be in [0, 1]")
    if config.elitism < 0:
        raise ValueError("elitism must be non-negative")
    if config.tournament_size < 1:
        raise ValueError("tournament_size must be positive")
    if config.mutation_swaps < 1:
        raise ValueError("mutation_swaps must be positive")

    start_time = perf_counter()
    rng = np.random.default_rng(seed)
    population = initial_population(instance, config.population_size, rng)
    cache: dict[tuple[int, ...], tuple[int, int, int, float]] = {}
    if fitness_evaluator is None:
        def fitness_evaluator(chromosome):
            return decode_fitness(instance, chromosome, mode=mode)

    def fitness(chromosome):
        if chromosome not in cache:
            cache[chromosome] = fitness_evaluator(chromosome)
        return cache[chromosome]

    fitnesses = [fitness(chromosome) for chromosome in population]

    best_index = min(
        range(len(population)),
        key=lambda i: (fitnesses[i], population[i]),
    )
    best_chromosome = population[best_index]
    best_fitness = fitnesses[best_index]
    no_improvement = 0
    history: list[dict[str, float | int]] = []

    def record(generation: int) -> None:
        current_best = min(fitnesses)
        feasible = [f for f in fitnesses if f[0] == 0]
        history.append(
            {
                "generation": generation,
                "best_U": current_best[0],
                "best_V": current_best[1],
                "best_F1": current_best[2],
                "best_F2": current_best[3],
                "mean_F1": float(np.mean([f[2] for f in feasible]))
                if feasible
                else float("nan"),
                "mean_F2": float(np.mean([f[3] for f in feasible]))
                if feasible
                else float("nan"),
                "feasible_ratio": len(feasible) / len(fitnesses),
            }
        )
        if trace:
            history[-1].update(
                elapsed_sec=perf_counter() - start_time,
                fitness_requests=(generation + 1) * len(population),
                unique_evaluations=len(cache),
                unique_chromosome_ratio=len(set(population)) / len(population),
                mean_hamming_to_best=float(np.mean(np.asarray(population) != best_chromosome)),
            )

    record(0)

    for generation in range(1, config.generations + 1):
        if max_runtime_sec is not None and perf_counter() - start_time >= max_runtime_sec:
            break
        elite_count = min(config.elitism, config.population_size)
        order = sorted(
            range(len(population)),
            key=lambda i: (fitnesses[i], population[i]),
        )
        next_population = [population[i] for i in order[:elite_count]]

        while len(next_population) < config.population_size:
            parent_a = _tournament(
                population, fitnesses, config.tournament_size, rng
            )
            if rng.random() < config.crossover_probability:
                parent_b = _tournament(
                    population, fitnesses, config.tournament_size, rng
                )
                child = order_crossover(parent_a, parent_b, rng)
            else:
                child = parent_a
            if rng.random() < config.mutation_probability:
                child = swap_mutation(child, rng, config.mutation_swaps)
            next_population.append(child)

        population = next_population
        fitnesses = [fitness(chromosome) for chromosome in population]

        current_index = min(
            range(len(population)),
            key=lambda i: (fitnesses[i], population[i]),
        )
        current_fitness = fitnesses[current_index]
        if current_fitness < best_fitness:
            best_fitness = current_fitness
            best_chromosome = population[current_index]
            no_improvement = 0
        else:
            no_improvement += 1

        record(generation)

        if config.patience > 0 and no_improvement >= config.patience:
            break

    best_schedule = (
        decode(instance, best_chromosome, mode=mode)
        if schedule_decoder is None else schedule_decoder(best_chromosome)
    )
    return GAResult(
        seed=seed,
        best_chromosome=best_chromosome,
        best_schedule=best_schedule,
        history=pd.DataFrame(history),
        generations_run=len(history) - 1,
        unique_evaluations=len(cache),
    )


def run_independent(
    instance: Instance,
    config: GAConfig,
    seeds: Iterable[int],
    mode: str = "append",
) -> list[GAResult]:
    return [run_ga(instance, config, int(seed), mode=mode) for seed in seeds]
