from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from scheduler.data import load_instance, validate_schedule
from scheduler.ga import GAConfig, run_ga
from scheduler.gwo import COMPARISON_COLUMNS, GWOConfig, run_gwo

ROOT = Path(__file__).resolve().parent

INSTANCE_OPTIONS = {
    "Tiny · S0 · 8 order": "synthetic/instances/tiny",
    "Baseline · S0 · 100 order": "synthetic/instances/baseline_100",
    "Tiny · TL1 · 8 order": "synthetic/instances/traffic_refined/tiny",
    "Baseline · TL1 · 100 order": "synthetic/instances/traffic_refined/baseline_100",
}

PALETTE = ["#176B66", "#2F8F83", "#78B7A8", "#E5A45B", "#6C8290", "#9C78A5"]


@st.cache_resource(show_spinner="Memuat dataset dan travel time...")
def get_instance(relative_path: str):
    """Load one repository instance and cache it for the current app session."""
    return load_instance(ROOT / relative_path)


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --deep-teal: #174F4B;
            --teal: #24796F;
            --mint: #DDEFE9;
            --canvas: #F4F8F6;
            --ink: #183D39;
            --muted: #647D78;
        }
        [data-testid="stAppViewContainer"] { background: var(--canvas); }
        [data-testid="stHeader"] { background: rgba(244,248,246,0.85); }
        .block-container { max-width: 1440px; padding-top: 1.5rem; padding-bottom: 3rem; }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #174F4B 0%, #236C63 100%);
        }
        [data-testid="stSidebar"] * { color: #F7FBF9; }
        [data-testid="stSidebar"] [data-baseweb="select"] * { color: #183D39; }
        [data-testid="stSidebar"] input { color: #183D39 !important; }
        .hero {
            padding: 1.65rem 1.9rem;
            border-radius: 20px;
            background: linear-gradient(112deg, #174F4B 0%, #24796F 62%, #4A9A88 100%);
            color: #FFFFFF;
            margin-bottom: 1.25rem;
            box-shadow: 0 10px 28px rgba(23,79,75,0.13);
        }
        .hero-kicker { font-size: .76rem; letter-spacing: .13em; text-transform: uppercase; opacity: .82; }
        .hero h1 { color: white; font-size: 2rem; margin: .35rem 0 .35rem 0; font-weight: 750; }
        .hero p { color: #E8F4F0; margin: 0; font-size: .98rem; }
        .section-label { color: #24796F; text-transform: uppercase; letter-spacing: .1em; font-size: .75rem; font-weight: 750; }
        .soft-card {
            background: #FFFFFF; border: 1px solid #DFEAE6; border-radius: 16px;
            padding: 1rem 1.1rem; box-shadow: 0 4px 16px rgba(24,61,57,.04);
        }
        div[data-testid="stMetric"] {
            background: #FFFFFF; border: 1px solid #DFEAE6; padding: 13px 16px;
            border-radius: 14px; box-shadow: 0 4px 16px rgba(24,61,57,.035);
        }
        div[data-testid="stMetricLabel"] { color: #647D78; }
        div[data-testid="stMetricValue"] { color: #174F4B; }
        div.stButton > button[kind="primary"] {
            background: #24796F; border: 1px solid #24796F; color: white;
            border-radius: 10px; font-weight: 650; min-height: 2.8rem;
        }
        div.stButton > button[kind="primary"]:hover { background: #174F4B; border-color: #174F4B; }
        div.stDownloadButton > button { border-radius: 10px; border-color: #B9D4CC; color: #174F4B; }
        h2, h3 { color: #174F4B; }
        [data-testid="stDataFrame"] { border: 1px solid #DFEAE6; border-radius: 12px; overflow: hidden; }
        .small-note { color: #647D78; font-size: .83rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(kicker: str, title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-kicker">{kicker}</div>
            <h1>{title}</h1>
            <p>{description}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def json_safe(value: Any) -> Any:
    """Convert numpy/path values into JSON-compatible native values."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    return value


def build_summary(result_bundle: dict[str, Any]) -> dict[str, Any]:
    best_result = result_bundle["best_result"]
    schedule = best_result.best_schedule
    return json_safe(
        {
            "instance": result_bundle["instance_label"],
            "scenario": result_bundle["scenario"],
            "algorithm": result_bundle.get("algorithm_label", "Genetic Algorithm"),
            "algorithm_code": result_bundle.get("algorithm", "GA"),
            "decoder": result_bundle["decoder"],
            "seed_start": result_bundle["seed_start"],
            "config": result_bundle["config"],
            "best_fitness": schedule.fitness,
            "vehicles_used": list(schedule.vehicles_used),
            "unserved_orders": list(schedule.unserved),
            "active_span_min": schedule.active_span,
            "makespan_min": schedule.makespan,
            "runtime_sec_total": result_bundle["runtime_sec"],
            "validation": result_bundle["validation"],
            "runs": result_bundle["run_summaries"],
        }
    )


def render_overview(instance, instance_label: str) -> None:
    scenario = instance.config.get("scenario", "S0")
    page_header(
        "PORT OPERATIONS · OPTIMIZATION DASHBOARD",
        "Tanjung Perak Logistics Optimizer",
        "Dashboard simulasi penjadwalan distribusi peti kemas berbasis Genetic Algorithm (GA) dan Discrete Grey Wolf Optimizer (DGWO).",
    )

    st.markdown('<div class="section-label">Dataset overview</div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total order", f"{instance.n_orders:,}")
    c2.metric("Pelanggan unik", f"{instance.orders['customer_id'].nunique():,}")
    c3.metric("Armada tersedia", f"{instance.n_vehicles:,}")
    c4.metric("Planning horizon", f"{instance.horizon:.0f} menit")

    left, right = st.columns([1.15, 0.85], gap="large")
    with left:
        st.subheader("Ringkasan instance")
        st.write(f"**Dataset:** {instance_label}")
        st.write(f"**Skenario perjalanan:** {scenario}")
        st.write("**Algoritma tersedia:** Genetic Algorithm (GA) dan Discrete GWO (DGWO)")
        st.write("**Decoder yang tersedia:** Append dan Insertion")
        st.write(f"**Fleet lower bound:** {instance.config.get('fleet_lower_bound', 'Tidak tercantum')}")
        st.write(f"**Time window coverage:** {100 * float(instance.config.get('time_window_coverage', 0)):.0f}%")
        st.write(f"**Lebar time window:** {instance.config.get('time_window_width_min', '—')} menit")
    with right:
        st.subheader("Rata-rata durasi order")
        avg_out = float(instance.orders["outbound_travel_min"].mean())
        avg_in = float(instance.orders["inbound_travel_min"].mean())
        avg_trip = float(instance.orders["trip_duration_min"].mean())
        bar_df = pd.DataFrame(
            {"Komponen": ["Pergi", "Pulang", "Total trip"], "Menit": [avg_out, avg_in, avg_trip]}
        )
        fig = px.bar(
            bar_df,
            x="Komponen",
            y="Menit",
            color="Komponen",
            color_discrete_sequence=PALETTE,
            text_auto=".1f",
        )
        fig.update_layout(
            showlegend=False,
            margin=dict(l=8, r=8, t=15, b=8),
            height=260,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            yaxis_title="Durasi (menit)",
            xaxis_title="",
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    st.subheader("Preview order")
    preview_cols = [
        "order_id", "customer_id", "outbound_travel_min", "inbound_travel_min",
        "trip_duration_min", "tw_earliest_min", "tw_latest_min",
    ]
    st.dataframe(
        instance.orders[preview_cols].head(12).round(2),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        "Catatan: lokasi pelanggan dan waktu perjalanan merupakan bagian dari dataset simulasi berbasis OSM dan parameter operasional referensi, bukan transaksi aktual TPS."
    )


def _run_experiment(
    *,
    algorithm: str,
    algorithm_label: str,
    instance,
    instance_label: str,
    instance_path: str,
    config_dict: dict[str, Any],
    decoder: str,
    seed: int,
    runs: int,
    runner,
) -> dict[str, Any]:
    run_results = []
    run_summaries = []
    progress = st.progress(0, text="Menyiapkan optimasi...")
    status = st.empty()
    started = time.perf_counter()

    for run_index in range(runs):
        run_seed = seed + run_index
        status.info(f"Menjalankan {algorithm} · run {run_index + 1}/{runs} · seed {run_seed}")
        run_started = time.perf_counter()
        result = runner(run_seed)
        run_runtime_sec = time.perf_counter() - run_started
        run_results.append(result)

        # Validate each run independently so exported comparison rows carry
        # an actual feasibility status rather than inferring it from metrics.
        run_validation = None
        run_validation_error = None
        if not result.best_schedule.unserved:
            try:
                run_validation = validate_schedule(instance, result.best_schedule)
            except Exception as exc:
                run_validation_error = f"{type(exc).__name__}: {exc}"
        run_feasible = bool(
            run_validation is not None and run_validation.get("feasible", False)
        )

        step_count = getattr(
            result,
            "generations_run",
            getattr(result, "iterations_run", 0),
        )
        run_summaries.append(
            {
                "algorithm": algorithm,
                "instance": instance.name,
                "scenario": instance.config.get("scenario", "S0"),
                "decoder": decoder,
                "run": run_index + 1,
                "seed": run_seed,
                "unserved_orders": result.best_schedule.n_unserved,
                "vehicles_used": result.best_schedule.n_vehicles,
                "active_span_min": result.best_schedule.active_span,
                "makespan_min": result.best_schedule.makespan,
                "runtime_sec": run_runtime_sec,
                "fitness_evaluations": result.unique_evaluations,
                "iterations_run": step_count,
                "feasible": run_feasible,
                "validation_error": run_validation_error,
                "fitness": list(result.best_schedule.fitness),
            }
        )
        progress.progress((run_index + 1) / runs, text=f"Selesai {run_index + 1} dari {runs} run")

    runtime_sec = time.perf_counter() - started
    best_result = min(
        run_results,
        key=lambda item: (item.best_schedule.fitness, item.best_chromosome),
    )

    validation = None
    validation_error = None
    if not best_result.best_schedule.unserved:
        try:
            validation = validate_schedule(instance, best_result.best_schedule)
        except Exception as exc:  # Keep the run visible; never silently mark it valid.
            validation_error = f"{type(exc).__name__}: {exc}"

    progress.empty()
    status.empty()

    return {
        "algorithm": algorithm,
        "algorithm_label": algorithm_label,
        "instance_label": instance_label,
        "instance_path": instance_path,
        "scenario": instance.config.get("scenario", "S0"),
        "decoder": decoder,
        "seed_start": seed,
        "config": {**config_dict, "runs": runs},
        "best_result": best_result,
        "all_results": run_results,
        "run_summaries": run_summaries,
        "validation": validation,
        "validation_error": validation_error,
        "runtime_sec": runtime_sec,
    }


def run_ga_experiment(instance, instance_label: str, instance_path: str, config: GAConfig, decoder: str, seed: int, runs: int):
    return _run_experiment(
        algorithm="GA",
        algorithm_label="Genetic Algorithm",
        instance=instance,
        instance_label=instance_label,
        instance_path=instance_path,
        config_dict={
            "population_size": config.population_size,
            "generations": config.generations,
            "tournament_size": config.tournament_size,
            "crossover_probability": config.crossover_probability,
            "mutation_probability": config.mutation_probability,
            "elitism": config.elitism,
            "patience": config.patience,
        },
        decoder=decoder,
        seed=seed,
        runs=runs,
        runner=lambda run_seed: run_ga(instance, config, seed=run_seed, mode=decoder),
    )


def run_gwo_experiment(instance, instance_label: str, instance_path: str, config: GWOConfig, decoder: str, seed: int, runs: int):
    return _run_experiment(
        algorithm="DGWO",
        algorithm_label="Discrete Grey Wolf Optimizer",
        instance=instance,
        instance_label=instance_label,
        instance_path=instance_path,
        config_dict={
            "pack_size": config.pack_size,
            "iterations": config.iterations,
            "patience": config.patience,
            "a_start": config.a_start,
            "use_heuristic_seeds": config.use_heuristic_seeds,
        },
        decoder=decoder,
        seed=seed,
        runs=runs,
        runner=lambda run_seed: run_gwo(instance, config, seed=run_seed, mode=decoder),
    )


def render_optimization(instance, instance_label: str, instance_path: str, controls: dict[str, Any]) -> None:
    algorithm = controls["algorithm"]
    if algorithm == "DGWO":
        page_header(
            "OPTIMIZATION WORKSPACE",
            "Jalankan Discrete Grey Wolf Optimizer",
            "Atur parameter kawanan serigala (pack), jalankan optimasi DGWO, lalu periksa jadwal terbaik yang dihasilkan.",
        )
        st.info(
            "DGWO memakai representasi permutasi, 3 pemimpin unik (Alpha, Beta, Delta), kontrol eksplorasi-eksploitasi a: 2 -> 0, dan decoder yang sama dengan GA."
        )
    else:
        page_header(
            "OPTIMIZATION WORKSPACE",
            "Jalankan Genetic Algorithm",
            "Atur parameter pencarian, jalankan optimasi GA, lalu periksa jadwal terbaik yang dihasilkan.",
        )
        st.info(
            "GA memakai representasi permutasi, tournament selection, Order Crossover (OX), swap mutation, dan elitism dengan decoder yang sama."
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Algoritma", algorithm)
    c2.metric("Instance", instance_label.split(" · ")[0])
    c3.metric("Jumlah order", instance.n_orders)
    c4.metric("Decoder", controls["decoder"].capitalize())

    st.subheader("Konfigurasi algoritma")
    if algorithm == "DGWO":
        config = GWOConfig(
            pack_size=controls["pack_size"],
            iterations=controls["iterations"],
            patience=controls["patience"],
            a_start=controls["a_start"],
            use_heuristic_seeds=controls["use_heuristic_seeds"],
        )
        config_rows = [
            ("Pack size", config.pack_size),
            ("Iterations", config.iterations),
            ("a_start (linear -> 0)", config.a_start),
            ("Heuristic seeding", "Aktif" if config.use_heuristic_seeds else "Nonaktif"),
            ("Patience", config.patience),
            ("Independent runs", controls["runs"]),
            ("Seed awal", controls["seed"]),
        ]
    else:
        config = GAConfig(
            population_size=controls["population_size"],
            generations=controls["generations"],
            tournament_size=controls["tournament_size"],
            crossover_probability=controls["crossover_probability"],
            mutation_probability=controls["mutation_probability"],
            elitism=controls["elitism"],
            patience=controls["patience"],
        )
        config_rows = [
            ("Population size", config.population_size),
            ("Generations", config.generations),
            ("Tournament size", config.tournament_size),
            ("Crossover probability", config.crossover_probability),
            ("Mutation probability", config.mutation_probability),
            ("Elitism", config.elitism),
            ("Patience", config.patience),
            ("Independent runs", controls["runs"]),
            ("Seed awal", controls["seed"]),
        ]
    config_df = pd.DataFrame(config_rows, columns=["Parameter", "Nilai"])
    st.dataframe(config_df, width="stretch", hide_index=True)

    if st.button(f"▶  Jalankan optimasi {algorithm}", type="primary", width="stretch"):
        try:
            with st.spinner(f"{algorithm} sedang mengevaluasi kandidat jadwal..."):
                if algorithm == "DGWO":
                    result_bundle = run_gwo_experiment(
                        instance=instance,
                        instance_label=instance_label,
                        instance_path=instance_path,
                        config=config,
                        decoder=controls["decoder"],
                        seed=controls["seed"],
                        runs=controls["runs"],
                    )
                else:
                    result_bundle = run_ga_experiment(
                        instance=instance,
                        instance_label=instance_label,
                        instance_path=instance_path,
                        config=config,
                        decoder=controls["decoder"],
                        seed=controls["seed"],
                        runs=controls["runs"],
                    )
            st.session_state["last_optimization"] = result_bundle
            session_key = (
                "last_dgwo_optimization"
                if algorithm == "DGWO"
                else "last_ga_optimization"
            )
            st.session_state[session_key] = result_bundle
            st.session_state.pop("route_gif", None)
            schedule = result_bundle["best_result"].best_schedule
            if schedule.unserved:
                st.warning(f"Optimasi selesai, tetapi masih ada {schedule.n_unserved} order yang belum terlayani.")
            elif result_bundle["validation"] and result_bundle["validation"].get("feasible"):
                st.success("Optimasi selesai dan jadwal lolos independent validation.")
            elif result_bundle["validation_error"]:
                st.warning("Optimasi selesai, tetapi validator mengembalikan error. Periksa detail pada halaman Hasil.")
            else:
                st.info("Optimasi selesai. Periksa status validasi pada halaman Hasil.")
            st.markdown("Buka halaman **Hasil Optimasi** untuk melihat jadwal, grafik, dan mengunduh output.")
        except Exception as exc:
            st.error(f"Optimasi gagal: {type(exc).__name__}: {exc}")
            st.exception(exc)


def render_results() -> None:
    page_header(
        "OPTIMIZATION OUTPUT",
        "Hasil Optimasi",
        "Ringkasan fitness, validasi jadwal, convergence, dan detail penugasan kendaraan.",
    )
    bundle = st.session_state.get("last_optimization")
    if bundle is None:
        st.warning("Belum ada hasil optimasi. Buka halaman Jalankan Optimasi dan jalankan GA terlebih dahulu.")
        return

    result = bundle["best_result"]
    schedule = result.best_schedule
    fitness = schedule.fitness
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Kendaraan digunakan", schedule.n_vehicles)
    c2.metric("Total active span", f"{schedule.active_span:,.2f} min")
    c3.metric("Order tidak terlayani", schedule.n_unserved)
    c4.metric("Runtime", f"{bundle['runtime_sec']:.2f} s")

    st.markdown(
        f"**Algoritma:** {bundle.get('algorithm', 'GA')}  ·  "
        f"**Instance:** {bundle['instance_label']}  ·  "
        f"**Scenario:** {bundle['scenario']}  ·  "
        f"**Decoder:** {bundle['decoder']}  ·  "
        f"**Fitness:** `{fitness}`"
    )
    if schedule.unserved:
        st.error("Jadwal belum lengkap. Order berikut tidak berhasil ditempatkan: " + ", ".join(schedule.unserved))
    elif bundle["validation"] and bundle["validation"].get("feasible"):
        st.success("Independent validation: FEASIBLE")
    elif bundle["validation_error"]:
        st.error("Validator gagal: " + bundle["validation_error"])
    elif bundle["validation"] is not None:
        st.warning("Validator selesai, tetapi status feasible tidak bernilai True. Periksa detail validasi.")
    else:
        st.warning("Status validasi belum tersedia.")

    tab_schedule, tab_convergence, tab_runs = st.tabs(["Jadwal kendaraan", "Convergence", "Ringkasan run"])
    with tab_schedule:
        if schedule.rows.empty:
            st.info("Belum ada order yang berhasil dijadwalkan.")
        else:
            st.subheader("Gantt chart jadwal kendaraan")
            chart_data = schedule.rows.copy()
            chart_data["duration_min"] = (
                chart_data["finish_min"] - chart_data["start_min"]
            )
            vehicle_order = list(schedule.vehicles_used)
            vehicle_colors = {
                vehicle: PALETTE[index % len(PALETTE)]
                for index, vehicle in enumerate(vehicle_order)
            }

            # Use a numeric horizontal bar chart instead of px.timeline.
            # px.timeline interprets numeric minute values as timestamps in some
            # Plotly versions, which creates a misleading 1969/1970 x-axis.
            custom_data = chart_data[
                ["order_id", "start_min", "service_start_min", "finish_min"]
            ].to_numpy()
            fig = go.Figure(
                go.Bar(
                    x=chart_data["duration_min"],
                    y=chart_data["vehicle_id"],
                    base=chart_data["start_min"],
                    orientation="h",
                    marker={
                        "color": [vehicle_colors[v] for v in chart_data["vehicle_id"]],
                        "line": {"color": "#FFFFFF", "width": 1},
                    },
                    text=chart_data["order_id"],
                    textposition="inside",
                    insidetextanchor="middle",
                    textfont={"color": "#FFFFFF", "size": 11},
                    customdata=custom_data,
                    hovertemplate=(
                        "<b>Order %{customdata[0]}</b><br>"
                        "Kendaraan: %{y}<br>"
                        "Mulai aktivitas: %{customdata[1]:.2f} menit<br>"
                        "Mulai pelayanan: %{customdata[2]:.2f} menit<br>"
                        "Selesai: %{customdata[3]:.2f} menit<br>"
                        "Durasi: %{x:.2f} menit<extra></extra>"
                    ),
                )
            )
            max_finish = float(chart_data["finish_min"].max())
            fig.update_yaxes(
                title="Kendaraan",
                categoryorder="array",
                categoryarray=list(reversed(vehicle_order)),
                automargin=True,
            )
            fig.update_xaxes(
                title="Waktu sejak awal shift (menit)",
                range=[0, max_finish * 1.05 if max_finish > 0 else 1],
                dtick=60,
                tickformat=".0f",
                ticksuffix=" min",
                showgrid=True,
                gridcolor="#E6EEEB",
                zeroline=True,
                zerolinecolor="#B9D4CC",
            )
            fig.update_layout(
                barmode="overlay",
                height=max(360, 52 * schedule.n_vehicles + 140),
                margin=dict(l=10, r=18, t=20, b=45),
                showlegend=False,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#FFFFFF",
                font={"color": "#183D39"},
            )
            st.plotly_chart(fig, width="stretch")
            st.caption("Setiap batang menunjukkan satu order dari mulai aktivitas di depot hingga kendaraan menyelesaikan perjalanan kembali.")
            st.subheader("Detail jadwal")
            st.dataframe(schedule.rows.round(3), width="stretch", hide_index=True)
            csv_bytes = schedule.rows.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇  Unduh best_schedule.csv",
                data=csv_bytes,
                file_name="best_schedule.csv",
                mime="text/csv",
            )

    with tab_convergence:
        history = result.history.copy()
        if history.empty:
            st.info("History konvergensi tidak tersedia.")
        else:
            step_col = "iteration" if "iteration" in history.columns else "generation"
            step_label = "Iterasi" if step_col == "iteration" else "Generasi"
            left, right = st.columns(2)
            with left:
                st.subheader("Jumlah kendaraan terbaik")
                fig1 = px.line(history, x=step_col, y="best_F1", markers=True)
                fig1.update_traces(line_color="#24796F", marker_color="#24796F")
                fig1.update_layout(
                    xaxis_title=step_label, yaxis_title="Kendaraan", height=310,
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
                    margin=dict(l=10, r=10, t=20, b=10),
                )
                st.plotly_chart(fig1, width="stretch")
            with right:
                st.subheader("Active span terbaik")
                fig2 = px.line(history, x=step_col, y="best_F2", markers=True)
                fig2.update_traces(line_color="#D99A4E", marker_color="#D99A4E")
                fig2.update_layout(
                    xaxis_title=step_label, yaxis_title="Active span (menit)", height=310,
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
                    margin=dict(l=10, r=10, t=20, b=10),
                )
                st.plotly_chart(fig2, width="stretch")
            if "feasible_ratio" in history.columns:
                st.subheader("Proporsi populasi feasible")
                fig3 = px.line(history, x=step_col, y="feasible_ratio", markers=True)
                fig3.update_traces(line_color="#6C8290")
                fig3.update_layout(
                    xaxis_title=step_label, yaxis_title="Proporsi feasible", yaxis_range=[0, 1], height=270,
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
                    margin=dict(l=10, r=10, t=20, b=10),
                )
                st.plotly_chart(fig3, width="stretch")
            history_csv = history.to_csv(index=False).encode("utf-8")
            st.download_button("⬇  Unduh convergence.csv", history_csv, "convergence.csv", "text/csv")

    with tab_runs:
        st.subheader("Hasil setiap independent run")
        run_df = pd.DataFrame(bundle["run_summaries"])
        st.dataframe(run_df, width="stretch", hide_index=True)
        st.caption("Seed tiap run dinaikkan satu per run. Hasil terbaik dipilih secara lexicographic berdasarkan fitness.")
        summary_json = json.dumps(build_summary(bundle), indent=2, ensure_ascii=False)
        st.download_button(
            "⬇  Unduh run_summary.json",
            data=summary_json.encode("utf-8"),
            file_name="run_summary.json",
            mime="application/json",
        )
        algo_code = str(bundle.get("algorithm", "GA"))
        comparison_columns = list(COMPARISON_COLUMNS)
        comparison_export = pd.DataFrame(bundle["run_summaries"])[comparison_columns]
        st.download_button(
            f"⬇  Unduh {algo_code} comparison_runs.csv",
            data=comparison_export.to_csv(index=False).encode("utf-8"),
            file_name=f"{algo_code.lower()}_comparison_runs.csv",
            mime="text/csv",
        )


def render_route_view() -> None:
    page_header(
        "GEOGRAPHIC VISUALIZATION",
        "Visualisasi Rute",
        "Animasi perjalanan kendaraan pada jaringan jalan OSM yang digunakan oleh instance terpilih.",
    )
    bundle = st.session_state.get("last_optimization")
    if bundle is None:
        st.warning("Jalankan optimasi dan hasilkan jadwal lengkap terlebih dahulu.")
        return
    instance = get_instance(bundle["instance_path"])
    schedule = bundle["best_result"].best_schedule
    if schedule.unserved:
        st.warning("Animasi rute hanya tersedia jika seluruh order berhasil dijadwalkan.")
        return

    st.info("Pembuatan animasi memuat graph jalan OSM dan dapat memerlukan waktu, terutama untuk instance 100 order.")
    col1, col2 = st.columns([1, 1])
    with col1:
        frames = st.select_slider("Jumlah frame animasi", options=[30, 40, 60, 80], value=40)
    with col2:
        fps = st.select_slider("Kecepatan animasi (FPS)", options=[5, 8, 10, 12], value=8)

    if st.button("▶  Buat animasi rute kendaraan", type="primary"):
        try:
            from scheduler.routes import animate_schedule

            with st.spinner("Memuat jaringan jalan dan merender animasi..."):
                with tempfile.TemporaryDirectory() as temp_dir:
                    gif_path = Path(temp_dir) / "schedule.gif"
                    animate_schedule(
                        instance,
                        schedule,
                        output_gif=gif_path,
                        output_preview=None,
                        frames=int(frames),
                        fps=int(fps),
                    )
                    gif_bytes = gif_path.read_bytes()
            st.session_state["route_gif"] = gif_bytes
            st.success("Animasi rute berhasil dibuat.")
        except Exception as exc:
            st.error(f"Gagal membuat animasi rute: {type(exc).__name__}: {exc}")
            st.exception(exc)

    gif_bytes = st.session_state.get("route_gif")
    if gif_bytes:
        st.image(gif_bytes, caption="Animasi pergerakan kendaraan berdasarkan jadwal hasil optimasi.")
        st.download_button(
            "⬇  Unduh schedule.gif",
            data=gif_bytes,
            file_name="schedule.gif",
            mime="image/gif",
        )


def _as_bool_series(series: pd.Series) -> pd.Series:
    """Parse common CSV boolean representations safely."""
    truthy = {"true", "1", "yes", "y", "pass", "feasible"}
    return series.astype(str).str.strip().str.lower().isin(truthy)


def _prepare_comparison_frame(frame: pd.DataFrame, expected_algorithm: str) -> pd.DataFrame:
    required = {
        "algorithm", "instance", "scenario", "decoder", "run", "seed",
        "unserved_orders", "vehicles_used", "active_span_min", "runtime_sec",
        "fitness_evaluations", "feasible",
    }
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(missing))

    data = frame.copy()
    data["algorithm"] = data["algorithm"].astype(str).str.strip().str.upper()
    data = data[data["algorithm"] == expected_algorithm.upper()].copy()
    if data.empty:
        raise ValueError(f"File tidak memiliki baris algorithm={expected_algorithm}.")

    numeric_columns = [
        "run", "seed", "unserved_orders", "vehicles_used", "active_span_min",
        "runtime_sec", "fitness_evaluations",
    ]
    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    if data[numeric_columns].isna().any().any():
        bad = data[numeric_columns].columns[data[numeric_columns].isna().any()].tolist()
        raise ValueError("Ada nilai numerik kosong/tidak valid pada: " + ", ".join(bad))
    data["feasible"] = _as_bool_series(data["feasible"])
    data["instance"] = data["instance"].astype(str)
    data["scenario"] = data["scenario"].astype(str)
    data["decoder"] = data["decoder"].astype(str)
    return data


def _comparison_template_bytes() -> bytes:
    columns = [
        "algorithm", "instance", "scenario", "decoder", "run", "seed",
        "unserved_orders", "vehicles_used", "active_span_min", "runtime_sec",
        "fitness_evaluations", "feasible",
    ]
    return (pd.DataFrame(columns=columns).to_csv(index=False)).encode("utf-8")


def _repo_comparison_path(instance, decoder: str, algorithm: str) -> Path:
    scenario = str(instance.config.get("scenario", "S0")).lower()
    folder = "dgwo" if algorithm.upper() == "DGWO" else "ga"
    return ROOT / "results" / folder / f"{instance.name}_{scenario}_{decoder}.csv"


def render_comparison(instance, instance_label: str, instance_path: str, decoder: str) -> None:
    page_header(
        "ALGORITHM EVALUATION",
        "Perbandingan GA vs DGWO",
        "Bandingkan dua algoritma standalone pada instance, objective, constraint, dan decoder yang sama.",
    )
    st.info(
        "GA dan DGWO sudah terintegrasi penuh. Data dapat berasal dari hasil run langsung pada sesi ini, file hasil tersimpan di repository (jika tersedia), atau file CSV yang diunggah."
    )

    st.subheader("Protokol perbandingan")
    comparison_df = pd.DataFrame(
        [
            ("Dataset dan skenario", "Sama untuk GA dan DGWO"),
            ("Objective dan constraint", "Sama; urutan fitness lexicographic tetap dipertahankan"),
            ("Schedule decoder", "Sama"),
            ("Independent seeds", "Gunakan seed berpasangan untuk setiap run"),
            ("Evaluation budget", "Samakan jumlah evaluasi fitness; jangan hanya menyamakan generasi/iterasi"),
            ("Metrik", "Feasibility, kendaraan, active span, runtime, evaluasi fitness"),
        ],
        columns=["Komponen", "Aturan"],
    )
    st.dataframe(comparison_df, width="stretch", hide_index=True)
    st.caption(
        "Catatan: jumlah kendaraan adalah objective prioritas pertama. Active span baru dibandingkan sebagai objective kedua di antara solusi dengan jumlah kendaraan sama."
    )

    st.download_button(
        "⬇  Unduh template comparison_runs.csv",
        data=_comparison_template_bytes(),
        file_name="comparison_runs_template.csv",
        mime="text/csv",
        help="Template kosong; isi satu baris untuk setiap independent run. Tidak berisi angka contoh/fiktif.",
    )
    with st.expander("Definisi kolom CSV hasil eksperimen"):
        st.markdown(
            """
            | Kolom | Arti |
            |---|---|
            | `algorithm` | `GA` atau `DGWO` |
            | `instance` | ID instance, misalnya `tiny` atau `baseline_100` |
            | `scenario` | `S0` atau `TL1` |
            | `decoder` | Decoder yang dipakai, misalnya `append` atau `insertion` |
            | `run`, `seed` | Nomor run dan random seed |
            | `unserved_orders` | Jumlah order yang tidak terlayani |
            | `vehicles_used` | Jumlah kendaraan yang digunakan |
            | `active_span_min` | Total active span dalam menit |
            | `runtime_sec` | Runtime satu run dalam detik |
            | `fitness_evaluations` | Jumlah evaluasi fitness menurut definisi yang disepakati |
            | `feasible` | `True` hanya jika jadwal lolos independent validation |
            """
        )

    latest_ga = st.session_state.get("last_ga_optimization")
    latest_dgwo = st.session_state.get("last_dgwo_optimization")
    matching_ga = bool(latest_ga and latest_ga.get("instance_path") == instance_path)
    matching_dgwo = bool(latest_dgwo and latest_dgwo.get("instance_path") == instance_path)
    repo_ga_path = _repo_comparison_path(instance, decoder, "GA")
    repo_dgwo_path = _repo_comparison_path(instance, decoder, "DGWO")

    col_ga, col_gwo = st.columns(2)
    with col_ga:
        use_session_ga = False
        if matching_ga:
            use_session_ga = st.checkbox(
                "Gunakan hasil GA terakhir dari sesi ini",
                value=True,
                key="comparison_use_session_ga",
                help="Hasil GA harus berasal dari instance yang sedang dipilih pada sidebar.",
            )
        use_repo_ga = False
        if repo_ga_path.is_file():
            use_repo_ga = st.checkbox(
                f"Gunakan hasil GA repository ({repo_ga_path.name})",
                value=not use_session_ga,
                key="comparison_use_repo_ga",
            )
        ga_upload = st.file_uploader(
            "Upload GA comparison_runs.csv (opsional)",
            type=["csv"],
            key="comparison_ga_upload",
        )
    with col_gwo:
        use_session_dgwo = False
        if matching_dgwo:
            use_session_dgwo = st.checkbox(
                "Gunakan hasil DGWO terakhir dari sesi ini",
                value=True,
                key="comparison_use_session_dgwo",
                help="Hasil DGWO harus berasal dari instance yang sedang dipilih pada sidebar.",
            )
        use_repo_dgwo = False
        if repo_dgwo_path.is_file():
            use_repo_dgwo = st.checkbox(
                f"Gunakan hasil DGWO repository ({repo_dgwo_path.name})",
                value=not use_session_dgwo,
                key="comparison_use_repo_dgwo",
            )
        gwo_upload = st.file_uploader(
            "Upload DGWO comparison_runs.csv (opsional)",
            type=["csv"],
            key="comparison_gwo_upload",
            help="Kosongkan untuk memakai hasil sesi ini atau file repository yang tersedia.",
        )

    ga_frame = None
    gwo_frame = None
    errors: list[str] = []

    if ga_upload is not None:
        try:
            ga_frame = _prepare_comparison_frame(pd.read_csv(ga_upload), "GA")
        except Exception as exc:
            errors.append(f"File GA: {type(exc).__name__}: {exc}")
    elif use_session_ga and matching_ga:
        try:
            ga_frame = _prepare_comparison_frame(
                pd.DataFrame(latest_ga["run_summaries"]), "GA"
            )
        except Exception as exc:
            errors.append(f"Hasil GA sesi ini: {type(exc).__name__}: {exc}")
    elif use_repo_ga and repo_ga_path.is_file():
        try:
            ga_frame = _prepare_comparison_frame(pd.read_csv(repo_ga_path), "GA")
        except Exception as exc:
            errors.append(f"File repository GA: {type(exc).__name__}: {exc}")

    if gwo_upload is not None:
        try:
            gwo_frame = _prepare_comparison_frame(pd.read_csv(gwo_upload), "DGWO")
        except Exception as exc:
            errors.append(f"File DGWO: {type(exc).__name__}: {exc}")
    elif use_session_dgwo and matching_dgwo:
        try:
            gwo_frame = _prepare_comparison_frame(
                pd.DataFrame(latest_dgwo["run_summaries"]), "DGWO"
            )
        except Exception as exc:
            errors.append(f"Hasil DGWO sesi ini: {type(exc).__name__}: {exc}")
    elif use_repo_dgwo and repo_dgwo_path.is_file():
        try:
            gwo_frame = _prepare_comparison_frame(pd.read_csv(repo_dgwo_path), "DGWO")
        except Exception as exc:
            errors.append(f"File repository DGWO: {type(exc).__name__}: {exc}")

    for message in errors:
        st.error(message)

    if ga_frame is None:
        st.warning(
            "Hasil GA untuk instance yang dipilih belum tersedia. Jalankan GA pada halaman Jalankan Optimasi atau upload CSV hasil GA."
        )
    if gwo_frame is None:
        st.warning(
            "Hasil DGWO untuk instance yang dipilih belum tersedia. Jalankan DGWO pada halaman Jalankan Optimasi atau upload CSV hasil DGWO."
        )

    if ga_frame is None or gwo_frame is None:
        st.subheader("Status data eksperimen")
        status_rows = [
            {"Algoritma": "GA", "Status": "Tersedia" if ga_frame is not None else "Menunggu hasil", "Jumlah run": 0 if ga_frame is None else len(ga_frame)},
            {"Algoritma": "DGWO", "Status": "Tersedia" if gwo_frame is not None else "Menunggu hasil", "Jumlah run": 0 if gwo_frame is None else len(gwo_frame)},
        ]
        st.dataframe(pd.DataFrame(status_rows), width="stretch", hide_index=True)
        return

    combined = pd.concat([ga_frame, gwo_frame], ignore_index=True)
    identity_columns = ["instance", "scenario", "decoder"]
    ga_identity = set(map(tuple, ga_frame[identity_columns].drop_duplicates().to_numpy()))
    gwo_identity = set(map(tuple, gwo_frame[identity_columns].drop_duplicates().to_numpy()))
    if ga_identity != gwo_identity:
        st.error(
            "GA dan DGWO tidak menggunakan kombinasi instance, scenario, dan decoder yang sama. "
            "Samakan kondisi eksperimen sebelum membandingkan hasil."
        )
        st.dataframe(combined, width="stretch", hide_index=True)
        return

    st.subheader("Ringkasan performa")
    summary_rows = []
    for algorithm in ["GA", "DGWO"]:
        group = combined[combined["algorithm"] == algorithm]
        feasible_group = group[group["feasible"]]
        best_row = None
        if not feasible_group.empty:
            best_row = feasible_group.sort_values(
                ["vehicles_used", "active_span_min", "runtime_sec"],
                ascending=[True, True, True],
            ).iloc[0]
        summary_rows.append(
            {
                "Algoritma": algorithm,
                "Jumlah run": len(group),
                "Feasibility rate (%)": 100 * group["feasible"].mean(),
                "Median kendaraan (feasible)": (
                    float(feasible_group["vehicles_used"].median()) if not feasible_group.empty else np.nan
                ),
                "Median active span (feasible)": (
                    float(feasible_group["active_span_min"].median()) if not feasible_group.empty else np.nan
                ),
                "Median runtime (s)": float(group["runtime_sec"].median()),
                "Best kendaraan": np.nan if best_row is None else int(best_row["vehicles_used"]),
                "Best active span (min)": np.nan if best_row is None else float(best_row["active_span_min"]),
            }
        )
    summary = pd.DataFrame(summary_rows)
    st.dataframe(summary.round(3), width="stretch", hide_index=True)

    feasible_combined = combined[combined["feasible"]]
    chart_left, chart_right = st.columns(2)
    with chart_left:
        st.subheader("Jumlah kendaraan per run")
        if feasible_combined.empty:
            st.warning("Belum ada run feasible dari kedua algoritma.")
        else:
            fig_vehicles = px.strip(
                feasible_combined,
                x="algorithm", y="vehicles_used", color="algorithm",
                color_discrete_map={"GA": "#176B66", "DGWO": "#E5A45B"},
                hover_data=["run", "seed", "active_span_min"],
            )
            fig_vehicles.update_layout(
                height=330, showlegend=False, xaxis_title="Algoritma", yaxis_title="Kendaraan",
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
            )
            st.plotly_chart(fig_vehicles, width="stretch")
    with chart_right:
        st.subheader("Runtime per run")
        fig_runtime = px.box(
            combined, x="algorithm", y="runtime_sec", color="algorithm", points="all",
            color_discrete_map={"GA": "#176B66", "DGWO": "#E5A45B"},
            hover_data=["run", "seed", "fitness_evaluations"],
        )
        fig_runtime.update_layout(
            height=330, showlegend=False, xaxis_title="Algoritma", yaxis_title="Runtime (detik)",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_runtime, width="stretch")

    st.subheader("Active span pada solusi feasible")
    if feasible_combined.empty:
        st.warning("Belum ada run feasible dari kedua algoritma.")
    else:
        fig_span = px.strip(
            feasible_combined, x="algorithm", y="active_span_min", color="algorithm",
            color_discrete_map={"GA": "#176B66", "DGWO": "#E5A45B"},
            hover_data=["run", "seed", "vehicles_used"],
        )
        fig_span.update_layout(
            height=330, showlegend=False, xaxis_title="Algoritma", yaxis_title="Active span (menit)",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_span, width="stretch")

    st.subheader("Detail seluruh run")
    display_columns = [
        "algorithm", "instance", "scenario", "decoder", "run", "seed",
        "unserved_orders", "vehicles_used", "active_span_min", "runtime_sec",
        "fitness_evaluations", "feasible",
    ]
    st.dataframe(combined[display_columns].round(4), width="stretch", hide_index=True)
    st.download_button(
        "⬇  Unduh hasil perbandingan gabungan",
        data=combined[display_columns].to_csv(index=False).encode("utf-8"),
        file_name="ga_vs_dgwo_comparison.csv",
        mime="text/csv",
    )
    st.caption(
        "Interpretasi: bandingkan jumlah kendaraan terlebih dahulu. Active span menjadi pembeda berikutnya hanya pada solusi dengan jumlah kendaraan yang sama. Runtime dan fitness evaluations dilaporkan sebagai metrik komputasi."
    )


def main() -> None:
    st.set_page_config(
        page_title="Tanjung Perak Logistics Optimizer",
        page_icon="⚓",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()

    st.sidebar.markdown("## ⚓ Tanjung Perak")
    st.sidebar.caption("Logistics Optimizer · ITS RKA")
    page = st.sidebar.radio(
        "Navigasi",
        ["Overview", "Jalankan Optimasi", "Hasil Optimasi", "Visualisasi Rute", "Perbandingan GA vs DGWO"],
    )
    st.sidebar.divider()
    st.sidebar.markdown("### Pengaturan instance")
    instance_label = st.sidebar.selectbox("Dataset dan skenario", list(INSTANCE_OPTIONS.keys()), index=0)
    relative_path = INSTANCE_OPTIONS[instance_label]
    try:
        instance = get_instance(relative_path)
    except Exception as exc:
        st.error(f"Dataset gagal dimuat: {type(exc).__name__}: {exc}")
        st.exception(exc)
        st.stop()

    st.sidebar.markdown("### Pengaturan algoritma")
    algorithm = st.sidebar.selectbox("Algoritma optimasi", ["GA", "DGWO"], index=0)
    decoder = st.sidebar.selectbox("Schedule decoder", ["append", "insertion"], index=0)

    if algorithm == "DGWO":
        pack_size = st.sidebar.number_input("Pack size", min_value=4, max_value=500, value=30, step=5)
        iterations = st.sidebar.number_input("Iterations", min_value=0, max_value=2000, value=40, step=10)
        a_start = st.sidebar.slider("a_start (eksplorasi awal)", 0.5, 4.0, 2.0, 0.1)
        use_heuristic_seeds = st.sidebar.checkbox("Gunakan heuristic seeding", value=True)
        patience = st.sidebar.number_input("Early stopping patience", min_value=0, max_value=500, value=20, step=5)
        population_size = 30
        generations = 40
        tournament_size = 3
        crossover_probability = 0.9
        mutation_probability = 0.1
        elitism = 2
    else:
        population_size = st.sidebar.number_input("Population size", min_value=4, max_value=500, value=30, step=5)
        generations = st.sidebar.number_input("Generations", min_value=0, max_value=2000, value=40, step=10)
        tournament_size = st.sidebar.number_input("Tournament size", min_value=1, max_value=20, value=3, step=1)
        crossover_probability = st.sidebar.slider("Crossover probability", 0.0, 1.0, 0.9, 0.05)
        mutation_probability = st.sidebar.slider("Mutation probability", 0.0, 1.0, 0.1, 0.05)
        elitism = st.sidebar.number_input("Elitism", min_value=0, max_value=50, value=2, step=1)
        patience = st.sidebar.number_input("Early stopping patience", min_value=0, max_value=500, value=20, step=5)
        pack_size = 30
        iterations = 40
        a_start = 2.0
        use_heuristic_seeds = True

    runs = st.sidebar.number_input("Independent runs", min_value=1, max_value=30, value=1, step=1)
    seed = st.sidebar.number_input("Seed awal", min_value=0, max_value=2_000_000_000, value=42, step=1)
    st.sidebar.caption("Untuk percobaan pertama gunakan Tiny + append + 1 run. Naikkan skala setelah alur berhasil.")

    controls = {
        "algorithm": algorithm,
        "decoder": decoder,
        "population_size": int(population_size),
        "generations": int(generations),
        "tournament_size": int(tournament_size),
        "crossover_probability": float(crossover_probability),
        "mutation_probability": float(mutation_probability),
        "elitism": int(elitism),
        "pack_size": int(pack_size),
        "iterations": int(iterations),
        "a_start": float(a_start),
        "use_heuristic_seeds": bool(use_heuristic_seeds),
        "patience": int(patience),
        "runs": int(runs),
        "seed": int(seed),
    }

    if page == "Overview":
        render_overview(instance, instance_label)
    elif page == "Jalankan Optimasi":
        render_optimization(instance, instance_label, relative_path, controls)
    elif page == "Hasil Optimasi":
        render_results()
    elif page == "Visualisasi Rute":
        render_route_view()
    elif page == "Perbandingan GA vs DGWO":
        render_comparison(instance, instance_label, relative_path, decoder)

    st.markdown("---")
    st.caption("Port Queue Optimizer · Final Project Kecerdasan Komputasional · ITS")


if __name__ == "__main__":
    main()
