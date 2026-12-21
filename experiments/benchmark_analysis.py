"""Build paired comparisons and presentation figures from the saved runs."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scheduler.benchmark import RESULTS, write_table

LABELS = ("Greedy append", "Greedy insertion", "GA append", "GA insertion")
COLORS = {label: color for label, color in zip(LABELS, ("#4466a8", "#41a6a0", "#c36630", "#993d65"))}
MARKERS = dict(zip(LABELS, ("s", "^", "D", "o")))
TOL = 1e-7


def portfolio(raw):
    """Pick the best feasible greedy outcome per decoder and charge all seven evaluations."""
    greedy = raw[raw.algorithm.str.startswith("Greedy")].copy()
    grouping = ["instance_id", "decoder"]
    greedy["portfolio_runtime_sec"] = greedy.groupby(grouping).runtime_sec.transform("sum")
    greedy = greedy.sort_values(["feasible", "unserved_orders", "vehicles_used", "total_active_min"],
                                ascending=[False, True, True, True]).drop_duplicates(grouping)
    greedy["selected_algorithm"] = greedy.algorithm
    greedy["runtime_sec"] = greedy.portfolio_runtime_sec
    greedy["algorithm"] = "Greedy"
    return greedy


def report_methods(raw):
    data = raw[raw.status == "complete"].copy()
    out = pd.concat([portfolio(data), data[data.algorithm == "GA"]], ignore_index=True)
    out["method"] = out.algorithm + " " + out.decoder
    return out


def paired_results(raw):
    data = raw[raw.status == "complete"]
    ga, greedy = data[data.algorithm == "GA"], portfolio(data)
    columns = ["feasible", "unserved_orders", "vehicles_used", "total_active_min", "runtime_sec"]
    both = greedy.sort_values(["feasible", "unserved_orders", "vehicles_used", "total_active_min"],
                              ascending=[False, True, True, True]).drop_duplicates("instance_id")
    results = []
    for label, frame, keys in (("same_decoder", greedy, ["instance_id", "decoder"]),
                               ("best_both_decoders", both, ["instance_id"])):
        paired = ga.merge(frame[keys + columns + ["selected_algorithm"]], on=keys, validate="many_to_one",
                          suffixes=("", "_greedy"))
        paired["scope"] = label
        paired["fleet_difference"] = (paired.vehicles_used - paired.vehicles_used_greedy).where(
            paired.feasible & paired.feasible_greedy)
        paired["active_difference_min"] = (paired.total_active_min - paired.total_active_min_greedy).where(
            paired.feasible & paired.feasible_greedy)
        paired["outcome"] = np.select(
            [paired.feasible & ~paired.feasible_greedy, ~paired.feasible & paired.feasible_greedy,
             ~paired.feasible & ~paired.feasible_greedy, paired.fleet_difference < 0, paired.fleet_difference > 0,
             paired.active_difference_min < -TOL, paired.active_difference_min > TOL],
            ["GA feasible only", "Greedy feasible only", "Both infeasible", "GA fewer trucks", "Greedy fewer trucks",
             "GA lower active time", "Greedy lower active time"], default="Tie",
        )
        results.append(paired[["scope", "instance_id", "n_orders", "difficulty", "dataset_seed", "algorithm_seed",
                               "decoder", "selected_algorithm", "feasible", "feasible_greedy",
                               "unserved_orders", "unserved_orders_greedy", "vehicles_used", "vehicles_used_greedy",
                               "fleet_difference", "active_difference_min", "runtime_sec", "runtime_sec_greedy", "outcome"]])
    return pd.concat(results, ignore_index=True)


def summarize_methods(methods):
    rows = []
    for key, group in methods.groupby(["n_orders", "difficulty", "method"]):
        valid = group[group.feasible]
        rows.append(dict(n_orders=key[0], difficulty=key[1], method=key[2], runs=len(group),
                         feasible_runs=len(valid), feasible_pct=100 * len(valid) / len(group),
                         mean_vehicles=valid.vehicles_used.mean(), mean_gap_pct=valid.fleet_gap_lb_pct.mean(),
                         mean_active_min=valid.total_active_min.mean(), mean_idle_min=valid.nonproductive_min.mean(),
                         median_unserved=group.unserved_orders.median(), median_runtime_sec=group.runtime_sec.median(),
                         mean_runtime_sec=group.runtime_sec.mean()))
    return pd.DataFrame(rows)


def error_bars(ax, methods, x, field, *, feasible_only=True, order=None):
    plotted = methods[methods.feasible] if feasible_only else methods
    tick_positions = sorted(methods[x].unique()) if order is None else range(len(order))
    for label in LABELS:
        part = plotted[plotted.method == label].copy()
        if part.empty:
            continue
        if order is not None:
            part[x] = part[x].map({label: rank for rank, label in enumerate(order)})
        per_seed = part.groupby([x, "dataset_seed"])[field].mean()
        stats = per_seed.groupby(level=0).agg(["mean", "std"]).reindex(tick_positions)
        mean, sd = stats["mean"], stats["std"].fillna(0)
        error = [sd.clip(upper=mean), sd.clip(upper=100 - mean)] if field == "feasible_pct" else sd
        ax.errorbar(stats.index, mean, yerr=error, color=COLORS[label], label=label,
                    marker=MARKERS[label], markersize=5, markerfacecolor="white", capsize=3, lw=1.6)
    if order is not None:
        ax.set_xticks(range(len(order)), order)


def finish(fig, directory, name, top=1.0):
    fig.tight_layout(rect=(0, 0, 1, top))
    directory.mkdir(parents=True, exist_ok=True)
    fig.savefig(directory / f"{name}.png", dpi=175, bbox_inches="tight")
    plt.close(fig)


def scalability_figures(raw, methods, trace, validation, out):
    sizes = sorted(methods.n_orders.unique())
    methods = methods.assign(feasible_pct=100 * methods.feasible.astype(float))
    specs = (
        ("vehicles_used", "vehicles_used", "Kendaraan terpakai", "Jumlah kendaraan", True),
        ("fleet_gap", "fleet_gap_lb_pct", "Jarak terhadap batas bawah armada", "Selisih terhadap batas bawah (%)", True),
        ("active_time", "total_active_min", "Total waktu aktif", "Waktu aktif (menit)", True),
        ("nonproductive_time", "nonproductive_min", "Waktu aktif nonproduktif", "Waktu nonproduktif (menit)", True),
        ("runtime", "runtime_sec", "Waktu komputasi", "Runtime (detik, skala log)", False),
        ("feasible_rate", "feasible_pct", "Tingkat keberhasilan melayani semua order", "Run feasible (%)", False),
    )
    for name, field, title, ylabel, conditioned in specs:
        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        error_bars(ax, methods, "n_orders", field, feasible_only=conditioned)
        ax.set(title=title, xlabel="Jumlah order", ylabel=ylabel, xticks=sizes)
        if name == "vehicles_used":
            base = validation[validation.difficulty == "D3"].groupby("n_orders")
            ax.plot(base.fleet_lower_bound.mean(), color="#333333", linestyle=":", label="Batas bawah armada")
            ax.plot(base.reference_vehicles_used.mean(), color="#767676", linestyle="--", label="LPT acuan")
        if name == "runtime":
            ax.set_yscale("log")
        if name == "feasible_rate":
            ax.set_ylim(-5, 105)
        ax.grid(alpha=0.22)
        ax.legend(fontsize=8)
        finish(fig, out, name)

    histories = trace.merge(raw[["run_id", "decoder", "n_orders", "total_workload_min"]], on="run_id",
                            validate="many_to_one")
    fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.2))
    subset = histories[histories.n_orders == 1000].copy()
    subset["nonproductive_min"] = (subset.best_F2 - subset.total_workload_min).clip(lower=0).where(subset.best_U == 0)
    for mode, group in subset.groupby("decoder"):
        for ax, field in zip(axes, ("best_U", "unique_chromosome_ratio", "nonproductive_min")):
            points = group.dropna(subset=[field])
            if points.empty:
                continue
            per_gen = points.groupby("generation")[field]
            avg, low, high = per_gen.median(), per_gen.quantile(.25), per_gen.quantile(.75)
            color = COLORS[f"GA {mode}"]
            ax.plot(avg.index, avg, label=f"GA {mode}", color=color)
            ax.fill_between(avg.index, low, high, alpha=.16, color=color)
    axes[0].set(title="Order belum terlayani", ylabel="Order pada solusi terbaik")
    axes[1].set(title="Keragaman populasi", ylabel="Proporsi kromosom unik")
    axes[2].set(title="Waktu nonproduktif (feasible)", ylabel="Menit pada solusi terbaik")
    for ax in axes:
        ax.set_xlabel("Generasi")
        ax.grid(alpha=.22)
        ax.legend(fontsize=8)
    fig.suptitle("Konvergensi GA pada 1.000 order")
    finish(fig, out, "ga_convergence")

    fig, ax = plt.subplots(figsize=(8, 4.3))
    for offset, mode in ((-.16, "append"), (.16, "insertion")):
        selection = raw[(raw.algorithm == "GA") & (raw.decoder == mode) & (raw.status == "complete")]
        values = [selection.loc[selection.n_orders == n, "unserved_orders"] for n in sizes]
        pieces = ax.boxplot(values, positions=np.arange(len(sizes)) + offset, widths=.27, patch_artist=True)
        for box in pieces["boxes"]:
            box.set_facecolor(COLORS[f"GA {mode}"])
            box.set_alpha(.72)
        ax.plot([], [], color=COLORS[f"GA {mode}"], lw=7, label=f"GA {mode}")
    ax.set(xticks=range(len(sizes)), xticklabels=sizes, xlabel="Jumlah order",
           ylabel="Order tidak terlayani", title="Variasi hasil GA antarseed")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=.22)
    finish(fig, out, "ga_boxplot")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharex=True)
    for label in LABELS:
        part = methods[methods.method == label]
        by_size = part.groupby("n_orders")
        runtime, rate = by_size.runtime_sec.median(), 100 * by_size.feasible.mean()
        gap = part[part.feasible].groupby("n_orders").fleet_gap_lb_pct.mean().reindex(runtime.index)
        for ax, quality in zip(axes, (rate, gap)):
            ax.plot(runtime, quality, "-o", label=label, color=COLORS[label], lw=1.4)
            for size, seconds in runtime.items():
                if size in (100, 1000) and np.isfinite(quality.loc[size]):
                    ax.annotate(str(size), (seconds, quality.loc[size]), xytext=(2, 3), textcoords="offset points", fontsize=7)
    axes[0].set_ylabel("Run feasible (%)")
    axes[1].set_ylabel("Gap armada pada run feasible (%)")
    for ax in axes:
        ax.set(xscale="log", xlabel="Median runtime (detik)")
        ax.grid(alpha=.22)
    axes[0].legend(fontsize=7)
    fig.suptitle("Kualitas solusi dan biaya komputasi")
    finish(fig, out, "quality_runtime_tradeoff")


def difficulty_figures(methods, workloads, out):
    scenarios = ["D1", "D2", "D3", "D4", "D5"]
    methods = methods.assign(feasible_pct=100 * methods.feasible.astype(float))
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4))
    for ax, field, title, valid_only in zip(
        axes, ("feasible_pct", "fleet_gap_lb_pct", "nonproductive_min"),
        ("Run feasible (%)", "Gap batas bawah armada (%)", "Waktu nonproduktif (menit)"), (False, True, True)
    ):
        error_bars(ax, methods, "difficulty", field, feasible_only=valid_only, order=scenarios)
        ax.set(xlabel="Skenario time window", ylabel=title)
        ax.grid(alpha=.22)
    axes[0].set_ylim(-3, 103)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.suptitle("Pengaruh time window pada 1.000 order", y=.98)
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, .91), ncol=4, frameon=False, fontsize=9)
    finish(fig, out, "difficulty_performance", top=.83)

    selection = methods[methods.feasible & methods.difficulty.isin(["D1", "D3"])]
    work = workloads.merge(selection[["run_id", "method", "difficulty"]], on="run_id", validate="many_to_one")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    bins = np.linspace(0, 540, 24)
    for ax, scenario in zip(axes, ("D1", "D3")):
        for label in LABELS:
            values = work.loc[(work.method == label) & (work.difficulty == scenario), "workload_min"]
            if len(values):
                ax.hist(values, bins=bins, density=True, histtype="step", lw=1.7, color=COLORS[label], label=label)
        ax.set(title=scenario, xlabel="Beban produktif per kendaraan (menit)")
        ax.grid(alpha=.22)
        handles, _ = ax.get_legend_handles_labels()
        if handles:
            ax.legend(fontsize=8)
        else:
            ax.text(.5, .5, "Tidak ada run feasible", transform=ax.transAxes, ha="center")
    axes[0].set_ylabel("Kerapatan distribusi")
    fig.suptitle("Distribusi beban kendaraan pada run feasible, 1.000 order")
    finish(fig, out, "vehicle_workload_distribution")


def mutation_pairs(raw):
    fields = ["feasible", "unserved_orders", "vehicles_used", "total_active_min", "runtime_sec",
              "best_generation", "final_unique_ratio", "final_mean_hamming_to_best"]
    keys = ["instance_id", "dataset_seed", "algorithm_seed", "decoder"]
    pair = raw[raw.algorithm == "GA"][keys + fields].merge(raw[raw.algorithm == "GA 5 swaps"][keys + fields],
                                                          on=keys, suffixes=("_single", "_five"), validate="one_to_one")
    pair["difference_unserved"] = pair.unserved_orders_five - pair.unserved_orders_single
    return pair


def window_alignment(validation):
    rows = []
    for row in validation[validation.n_orders == 1000].itertuples(index=False):
        folder = RESULTS.parent / row.path
        demand = pd.read_csv(folder / "orders.csv").merge(
            pd.read_csv(folder / "reference_schedule.csv"), on="order_id", validate="one_to_one"
        )
        windows = demand.tw_latest_min.rank()
        rho = windows.corr(demand.service_start_min.rank()) if windows.nunique() > 1 else np.nan
        rows.append({"difficulty": row.difficulty, "seed": row.dataset_seed, "edd_reference_spearman": rho})
    return pd.DataFrame(rows)


def analyze(results=RESULTS):
    plt.rcParams.update({"figure.facecolor": "white", "axes.spines.top": False,
                         "axes.spines.right": False, "font.size": 10})
    validation = pd.read_csv(results / "validation/validation_report.csv") if results == RESULTS else pd.read_csv(RESULTS / "validation/validation_report.csv")
    for phase in ("scalability", "time_window_difficulty"):
        folder = results / phase
        raw = pd.read_csv(folder / "raw_results.csv")
        methods = report_methods(raw)
        write_table(summarize_methods(methods), folder / "method_comparison.csv")
        write_table(paired_results(raw), folder / "paired_results.csv")
        if phase == "scalability":
            trace = pd.read_csv(folder / "convergence_history.csv")
            scalability_figures(raw, methods, trace, validation, folder / "figures")
        else:
            workload = pd.read_csv(folder / "vehicle_workloads.csv")
            difficulty_figures(methods, workload, folder / "figures")
    ablation = results / "validation/mutation_ablation"
    write_table(mutation_pairs(pd.read_csv(ablation / "raw_results.csv")), ablation / "paired_results.csv")
    write_table(window_alignment(validation), results / "validation/window_reference_alignment.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=RESULTS)
    analyze(parser.parse_args().results)
