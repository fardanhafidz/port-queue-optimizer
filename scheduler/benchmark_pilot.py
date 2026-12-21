"""Profile, check decoder parity, and calibrate the benchmark budget."""

from __future__ import annotations

import argparse
import cProfile
import io
import pstats
import tracemalloc
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from .benchmark import GA_CONFIG, RESULTS, write_table
from .data import REPO_ROOT, load_instance, validate_schedule
from .decoder import decode
from .ga import _seed_chromosomes, order_crossover, run_ga, swap_mutation
from .native_decoder import NativeDecoder, build_decoder
from synthetic.benchmark_instances import BASE, ORDER_SIZES


def run_pilot(output=RESULTS):
    library = build_decoder(REPO_ROOT / "cache/benchmark")
    validation = Path(output) / "validation"
    validation.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(81)
    rows, checks = [], []
    for n in (100, 500, 1000):
        name = ORDER_SIZES[n]
        instance = load_instance(BASE / "scalability" / name / f"{name}_seed_42")
        seeds = _seed_chromosomes(instance)
        random = tuple(map(int, rng.permutation(n)))
        for i in range(100):
            child = order_crossover(seeds[i % len(seeds)], random, rng)
            assert len(child) == n and set(child) == set(range(n))
            for swaps in (1, 5):
                mutated = swap_mutation(child, rng, swaps)
                assert len(mutated) == n and set(mutated) == set(child)
        for mode in ("append", "insertion"):
            native = NativeDecoder(instance, mode, library)
            for j, perm in enumerate([*seeds[:3], seeds[5], random]):
                tick = perf_counter()
                old = decode(instance, perm, mode)
                python_runtime = perf_counter() - tick
                tick = perf_counter()
                fast = native.schedule(perm)
                native_runtime = perf_counter() - tick
                assert fast.fitness == old.fitness and fast.unserved == old.unserved
                pd.testing.assert_frame_equal(fast.rows, old.rows, check_exact=True)
                checks.append({"n_orders": n, "decoder": mode, "candidate_index": j,
                               "python_decode_sec": python_runtime, "native_decode_sec": native_runtime,
                               "identical": True})
            for generations in (4, GA_CONFIG.generations):
                config = replace(GA_CONFIG, generations=generations)
                tick = perf_counter()
                result = run_ga(instance, config, 7, mode, fitness_evaluator=native.fitness,
                                schedule_decoder=native.schedule, trace=True)
                runtime = perf_counter() - tick
                schedule = result.best_schedule
                if not schedule.unserved:
                    validate_schedule(instance, schedule)
                rows.append({"n_orders": n, "decoder": mode, "population_size": config.population_size,
                             "generations": generations, "runtime_sec": runtime,
                             "fitness_requests": int(result.history.iloc[-1].fitness_requests),
                             "unique_evaluations": result.unique_evaluations, "feasible": not schedule.unserved,
                             "unserved": schedule.n_unserved, "vehicles": schedule.n_vehicles,
                             "active_min": schedule.active_span})
            if n == 1000:
                tracemalloc.start()
                run_ga(instance, GA_CONFIG, 7, mode, fitness_evaluator=native.fitness,
                       schedule_decoder=native.schedule, trace=True)
                rows[-1]["python_peak_tracemalloc_mib"] = tracemalloc.get_traced_memory()[1] / (1024 ** 2)
                tracemalloc.stop()
                buffer_fields = ("orders", "shifts", "seqs", "lengths", "spans", "trucks", "times", "result")
                rows[-1]["native_buffers_mib"] = sum(getattr(native, field).nbytes for field in buffer_fields) / (1024 ** 2)
        if n == 1000:
            profile = cProfile.Profile()
            profile.runcall(decode, instance, seeds[2], "insertion")
            buf = io.StringIO()
            pstats.Stats(profile, stream=buf).strip_dirs().sort_stats("tottime").print_stats(15)
            (validation / "decoder_profile_1000.txt").write_text(buf.getvalue().rstrip() + "\n", encoding="utf-8")
    write_table(pd.DataFrame(checks), validation / "decoder_parity.csv")
    write_table(pd.DataFrame(rows), validation / "pilot_results.csv")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RESULTS)
    run_pilot(parser.parse_args().output)
