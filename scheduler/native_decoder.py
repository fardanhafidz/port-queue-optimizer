"""Optional compiled benchmark backend. The default scheduler stays in Python."""

from __future__ import annotations

import ctypes
import os
import subprocess
from pathlib import Path

import numpy as np

from .decoder import _Decoded, _to_schedule, _validate_chromosome


def build_decoder(directory):
    directory.mkdir(exist_ok=True, parents=True)
    source = Path(__file__).with_name("benchmark_decoder.c")
    library = directory / ("benchmark_decoder.dll" if os.name == "nt" else "benchmark_decoder.so")
    if not library.exists() or library.stat().st_mtime_ns < source.stat().st_mtime_ns:
        subprocess.run(["gcc", "-std=c99", "-O3", "-fno-fast-math", "-ffp-contract=off", "-shared",
                        *([] if os.name == "nt" else ["-fPIC"]), str(source), "-o", str(library), "-lm"],
                       check=True)
    return library


class NativeDecoder:
    """One decoder with reusable buffers for one instance and mode."""

    def __init__(self, instance, mode, library):
        if mode not in ("append", "insertion"):
            raise ValueError(f"Unknown mode: {mode}")
        self.instance = instance
        self.insertion = int(mode == "insertion")
        n, k = instance.n_orders, instance.n_vehicles
        self.function = ctypes.CDLL(str(library)).decode_benchmark
        ints = np.ctypeslib.ndpointer(np.int32, flags="C_CONTIGUOUS")
        doubles = np.ctypeslib.ndpointer(np.float64, flags="C_CONTIGUOUS")
        self.function.argtypes = [ctypes.c_int] * 3 + [doubles, doubles, ints, ints, ints,
                                                     doubles, ints, doubles, doubles]
        self.function.restype = None
        self.orders = np.column_stack((instance.outbound, instance.inbound, instance.loading,
                                       instance.service, instance.return_handling,
                                       instance.tw_earliest, instance.tw_latest))
        self.shifts = np.column_stack((instance.shift_start, instance.shift_end))
        self.seqs = np.empty((k, n), np.int32)
        self.lengths = np.empty(k, np.int32)
        self.spans = np.empty((k, 2))
        self.trucks = np.empty(n, np.int32)
        self.times = np.empty((n, 3))
        self.result = np.empty(4)

    def _run(self, chromosome):
        _validate_chromosome(self.instance, chromosome)
        order = np.asarray(chromosome, dtype=np.int32)
        self.function(self.instance.n_orders, self.instance.n_vehicles, self.insertion,
                      self.orders, self.shifts, order, self.seqs, self.lengths, self.spans,
                      self.trucks, self.times, self.result)

    def fitness(self, chromosome):
        self._run(chromosome)
        return int(self.result[0]), 0, int(self.result[1]), float(self.result[2])

    def schedule(self, chromosome):
        self._run(chromosome)
        assignments = tuple((order, int(self.trucks[order]), *self.times[order])
                            for order in chromosome if self.trucks[order] >= 0)
        decoded = _Decoded(assignments, tuple(order for order in chromosome if self.trucks[order] < 0),
                           tuple(map(int, np.flatnonzero(self.lengths))),
                           float(self.result[2]), float(self.result[3]))
        return _to_schedule(self.instance, decoded)
