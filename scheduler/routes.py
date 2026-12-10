"""Road-network routes and animated schedule playback."""

from __future__ import annotations

import bisect
import gzip
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import networkx as nx
import numpy as np
import pandas as pd

from .data import DEFAULT_GRAPH_PATH, DEFAULT_ROUTING_WEIGHT, DEFAULT_TRAVEL_PATH, Instance, Schedule, routing_artifacts

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEPOT_PATH = (
    REPO_ROOT / "preprocessing" / "hasil_preprocessing" / "depot_snapped.csv"
)
DEFAULT_CUSTOMERS_PATH = (
    REPO_ROOT / "preprocessing" / "hasil_preprocessing" / "customers_snapped.csv"
)


@dataclass(frozen=True)
class Route:
    lon: np.ndarray
    lat: np.ndarray
    times: np.ndarray

    def point_at(self, elapsed: float) -> tuple[float, float]:
        if len(self.lon) == 1 or elapsed <= self.times[0]:
            return float(self.lon[0]), float(self.lat[0])
        if elapsed >= self.times[-1]:
            return float(self.lon[-1]), float(self.lat[-1])

        index = int(np.searchsorted(self.times, elapsed, side="right") - 1)
        index = max(0, min(index, len(self.times) - 2))
        span = self.times[index + 1] - self.times[index]
        fraction = 0.0 if span <= 0 else (elapsed - self.times[index]) / span
        lon = self.lon[index] + fraction * (self.lon[index + 1] - self.lon[index])
        lat = self.lat[index] + fraction * (self.lat[index + 1] - self.lat[index])
        return float(lon), float(lat)


@dataclass(frozen=True)
class _Motion:
    t0: float
    t1: float
    route: Route | None
    lon: float
    lat: float

    def point_at(self, t: float) -> tuple[float, float]:
        if self.route is not None:
            return self.route.point_at(t - self.t0)
        return self.lon, self.lat


def _parse_linestring(value: str) -> list[tuple[float, float]]:
    inner = value[value.find("(") + 1 : value.rfind(")")]
    points: list[tuple[float, float]] = []
    for chunk in inner.split(","):
        numbers = chunk.strip().split()
        if len(numbers) >= 2:
            points.append((float(numbers[0]), float(numbers[1])))
    return points


class RoadRouter:
    """Load the processed OSM graph and build depot-to-customer polylines."""

    def __init__(
        self,
        graph_path: str | Path = DEFAULT_GRAPH_PATH,
        depot_path: str | Path = DEFAULT_DEPOT_PATH,
        travel_path: str | Path = DEFAULT_TRAVEL_PATH,
        customers_path: str | Path = DEFAULT_CUSTOMERS_PATH,
        weight: str = DEFAULT_ROUTING_WEIGHT,
    ) -> None:
        self.weight = weight
        self.graph = self._load_graph(Path(graph_path), weight)
        depot = pd.read_csv(depot_path).iloc[0]
        self.depot_node = str(int(depot["road_node"]))
        self.depot_point = (
            float(depot["node_longitude"]),
            float(depot["node_latitude"]),
        )
        travel = pd.read_csv(travel_path)
        customers = pd.read_csv(customers_path)[["customer_id", "latitude", "longitude"]]
        self.travel = travel.merge(customers, on="customer_id", how="left", validate="one_to_one")
        if self.travel[["latitude", "longitude"]].isna().any().any():
            raise ValueError("missing customer coordinates after merge")
        self._out_paths: dict[str, list[str]] | None = None
        self._in_paths_rev: dict[str, list[str]] | None = None
        self._route_cache: dict[tuple[str, str, float], Route] = {}

    @staticmethod
    def _load_graph(path: Path, weight: str) -> nx.MultiDiGraph:
        with gzip.open(path, "rb") as handle:
            graph = nx.read_graphml(handle)
        for _, data in graph.nodes(data=True):
            data["x"] = float(data["x"])
            data["y"] = float(data["y"])
        for _, _, _, data in graph.edges(keys=True, data=True):
            data["travel_time"] = float(data["travel_time"])
            data[weight] = float(data[weight])
            data["length"] = float(data.get("length", 0.0))
            if not np.isfinite(data[weight]) or data[weight] < data["travel_time"] or data["travel_time"] <= 0:
                raise ValueError(f"Invalid routing weight {weight!r} in {path}")
        return graph

    def _ensure_paths(self) -> None:
        if self._out_paths is not None:
            return
        _, out_paths = nx.single_source_dijkstra(
            self.graph, self.depot_node, weight=self.weight
        )
        reversed_graph = self.graph.reverse(copy=False)
        _, in_paths = nx.single_source_dijkstra(
            reversed_graph, self.depot_node, weight=self.weight
        )
        self._out_paths = out_paths
        self._in_paths_rev = in_paths

    def _node_point(self, node: str) -> tuple[float, float]:
        return float(self.graph.nodes[node]["x"]), float(self.graph.nodes[node]["y"])

    def _edge_polyline(self, start: str, end: str, data: dict) -> list[tuple[float, float]]:
        value = data.get("geometry")
        points = (
            _parse_linestring(value)
            if isinstance(value, str) and value.startswith("LINESTRING")
            else []
        )
        if not points:
            points = [self._node_point(start), self._node_point(end)]
        else:
            start_point = self._node_point(start)
            end_point = self._node_point(end)
            if points[0] != start_point:
                points.insert(0, start_point)
            if points[-1] != end_point:
                points.append(end_point)
        return points

    def _path_route(self, path: list[str], total_time: float) -> Route:
        if len(path) == 1:
            lon, lat = self._node_point(path[0])
            return Route(
                lon=np.array([lon], dtype=float),
                lat=np.array([lat], dtype=float),
                times=np.array([0.0], dtype=float),
            )

        edge_points: list[list[tuple[float, float]]] = []
        edge_times: list[tuple[float, float]] = []
        for start, end in zip(path[:-1], path[1:]):
            edges = self.graph[start][end]
            _, data = min(edges.items(), key=lambda item: (item[1][self.weight], item[1]["length"], item[0]))
            edge_points.append(self._edge_polyline(start, end, data))
            edge_times.append((data["travel_time"], data[self.weight] - data["travel_time"]))

        total_edge_time = sum(drive + delay for drive, delay in edge_times)
        if not np.isclose(total_edge_time / 60, total_time, rtol=0, atol=1e-7):
            raise ValueError("Route duration does not match the instance travel time")
        scale = total_time / total_edge_time

        lons: list[float] = []
        lats: list[float] = []
        times: list[float] = []
        clock = 0.0
        for points, (drive, delay) in zip(edge_points, edge_times):
            distances = [0.0]
            for first, second in zip(points[:-1], points[1:]):
                distances.append(
                    distances[-1]
                    + float(np.hypot(second[0] - first[0], second[1] - first[1]))
                )
            segment_length = distances[-1] or 1.0
            for index, (lon, lat) in enumerate(points):
                point_time = clock + scale * drive * distances[index] / segment_length
                if lons and abs(lon - lons[-1]) < 1e-12 and abs(lat - lats[-1]) < 1e-12:
                    continue
                lons.append(lon)
                lats.append(lat)
                times.append(point_time)
            clock += scale * drive
            if delay:
                clock += scale * delay
                lon, lat = points[-1]
                lons.append(lon)
                lats.append(lat)
                times.append(clock)

        if not lons:
            lon, lat = self._node_point(path[0])
            return Route(np.array([lon]), np.array([lat]), np.array([0.0]))
        if times[-1] < total_time:
            times[-1] = total_time
        return Route(
            lon=np.asarray(lons, dtype=float),
            lat=np.asarray(lats, dtype=float),
            times=np.asarray(times, dtype=float),
        )

    def route(self, customer_id: str, direction: str, total_time: float) -> Route:
        key = (customer_id, direction, round(float(total_time), 9))
        cached = self._route_cache.get(key)
        if cached is not None:
            return cached

        self._ensure_paths()
        row = self.travel.loc[self.travel["customer_id"] == customer_id]
        if len(row) != 1:
            raise KeyError(f"customer {customer_id!r} not found exactly once")
        node = str(int(row.iloc[0]["road_node"]))
        if direction == "out":
            path = self._out_paths[node]
        elif direction == "in":
            path = list(reversed(self._in_paths_rev[node]))
        else:
            raise ValueError(f"direction must be 'out' or 'in', got {direction!r}")
        route = self._path_route(path, float(total_time))
        self._route_cache[key] = route
        return route

    def routes_for_instance(self, instance: Instance) -> dict[tuple[str, str], Route]:
        routes: dict[tuple[str, str], Route] = {}
        for row in instance.orders.itertuples(index=False):
            customer = str(row.customer_id)
            routes[(str(row.order_id), "out")] = self.route(
                customer, "out", float(row.outbound_travel_min)
            )
            routes[(str(row.order_id), "in")] = self.route(
                customer, "in", float(row.inbound_travel_min)
            )
        return routes

    def bounds(self, instance: Instance) -> tuple[float, float, float, float]:
        customer_ids = set(instance.orders["customer_id"].astype(str))
        frame = self.travel[
            self.travel["customer_id"].astype(str).isin(customer_ids)
        ]
        if frame.empty:
            frame = self.travel
        lon = pd.concat(
            [frame["longitude"], pd.Series([self.depot_point[0]])], ignore_index=True
        )
        lat = pd.concat(
            [frame["latitude"], pd.Series([self.depot_point[1]])], ignore_index=True
        )
        padding = 0.01
        return (
            float(lon.min() - padding),
            float(lon.max() + padding),
            float(lat.min() - padding),
            float(lat.max() + padding),
        )

    def background_segments(
        self,
        bounds: tuple[float, float, float, float],
        max_segments: int = 20000,
    ) -> list[list[tuple[float, float]]]:
        lon_min, lon_max, lat_min, lat_max = bounds
        major = {
            "motorway",
            "motorway_link",
            "trunk",
            "trunk_link",
            "primary",
            "primary_link",
            "secondary",
            "secondary_link",
            "tertiary",
            "tertiary_link",
        }
        segments: list[list[tuple[float, float]]] = []
        for start, end, _, data in self.graph.edges(keys=True, data=True):
            if data.get("highway") not in major:
                continue
            start_x, start_y = self._node_point(start)
            end_x, end_y = self._node_point(end)
            if (
                lon_min <= start_x <= lon_max
                and lon_min <= end_x <= lon_max
                and lat_min <= start_y <= lat_max
                and lat_min <= end_y <= lat_max
            ):
                segments.append([(start_x, start_y), (end_x, end_y)])
        if len(segments) > max_segments:
            step = max(1, len(segments) // max_segments)
            segments = segments[::step]
        return segments


def _build_motion(
    instance: Instance,
    schedule: Schedule,
    vehicle_id: str,
    routes: dict[tuple[str, str], Route],
    depot: tuple[float, float],
) -> list[_Motion]:
    rows = schedule.rows.loc[schedule.rows["vehicle_id"] == vehicle_id].sort_values(
        "start_min"
    )
    segments: list[_Motion] = []
    clock = float(
        instance.vehicles.loc[
            instance.vehicles["vehicle_id"] == vehicle_id, "shift_start_min"
        ].iloc[0]
    )
    depot_lon, depot_lat = depot

    def add_point(t0: float, t1: float, lon: float, lat: float) -> None:
        if t1 <= t0 + 1e-12:
            return
        segments.append(_Motion(t0, t1, None, lon, lat))

    def add_route(t0: float, t1: float, route: Route) -> None:
        if t1 <= t0 + 1e-12:
            return
        segments.append(_Motion(t0, t1, route, 0.0, 0.0))

    for row in rows.itertuples(index=False):
        order_id = str(row.order_id)
        order = instance.order_frame(order_id)
        start = float(row.start_min)
        service_start = float(row.service_start_min)
        finish = float(row.finish_min)
        out_route = routes[(order_id, "out")]
        in_route = routes[(order_id, "in")]

        if start > clock + 1e-12:
            add_point(clock, start, depot_lon, depot_lat)
        loading_end = start + float(order.loading_min)
        add_point(start, loading_end, depot_lon, depot_lat)

        arrival = loading_end + float(order.outbound_travel_min)
        add_route(loading_end, arrival, out_route)
        customer_lon, customer_lat = out_route.point_at(
            float(order.outbound_travel_min)
        )
        if service_start > arrival + 1e-12:
            add_point(arrival, service_start, customer_lon, customer_lat)

        service_end = service_start + float(order.service_min)
        add_point(service_start, service_end, customer_lon, customer_lat)
        return_arrival = service_end + float(order.inbound_travel_min)
        add_route(service_end, return_arrival, in_route)
        add_point(return_arrival, finish, depot_lon, depot_lat)
        clock = finish

    return segments


def _segment_at(
    segments: list[_Motion], starts: list[float], t: float
) -> _Motion | None:
    if not segments:
        return None
    if t <= starts[0]:
        return segments[0]
    index = bisect.bisect_right(starts, t) - 1
    index = max(0, min(index, len(segments) - 1))
    segment = segments[index]
    if t <= segment.t1:
        return segment
    return None


def _position_at(segments: list[_Motion], starts: list[float], t: float, depot: tuple[float, float]) -> tuple[float, float]:
    segment = _segment_at(segments, starts, t)
    if segment is None:
        return depot
    if t <= segment.t0:
        return segment.point_at(segment.t0)
    return segment.point_at(t)


def animate_schedule(
    instance: Instance,
    schedule: Schedule,
    output_gif: str | Path,
    output_preview: str | Path | None = None,
    frames: int = 80,
    fps: int = 10,
    router: RoadRouter | None = None,
) -> Path:
    """Render one schedule as a moving-truck GIF and a mid-run PNG preview."""
    if schedule.unserved:
        raise ValueError("cannot animate an incomplete schedule")
    if schedule.rows.empty:
        raise ValueError("schedule has no trips")
    if frames < 2:
        raise ValueError("frames must be at least 2")

    if router is None:
        travel_path, graph_path, weight = routing_artifacts(instance.config)
        router = RoadRouter(graph_path=graph_path, travel_path=instance.travel_path or travel_path, weight=weight)
    routes = router.routes_for_instance(instance)
    vehicles = list(schedule.vehicles_used)
    motion = {
        vehicle: _build_motion(instance, schedule, vehicle, routes, router.depot_point)
        for vehicle in vehicles
    }
    motion_starts = {
        vehicle: [segment.t0 for segment in segments]
        for vehicle, segments in motion.items()
    }

    bounds = router.bounds(instance)
    background = router.background_segments(bounds)
    lon_min, lon_max, lat_min, lat_max = bounds

    lon_span = max(lon_max - lon_min, 1e-9)
    lat_span = max(lat_max - lat_min, 1e-9)
    if lat_span >= lon_span:
        figure_width = max(6.0, 9.0 * lon_span / lat_span)
        figure_height = 9.0
    else:
        figure_width = 9.0
        figure_height = max(6.0, 9.0 * lat_span / lon_span)

    fig, ax = plt.subplots(figsize=(figure_width, figure_height), dpi=90)
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.92)
    if background:
        ax.add_collection(
            LineCollection(
                background,
                colors="#d7d9dc",
                linewidths=0.32,
                alpha=0.75,
                zorder=1,
            )
        )
    ax.scatter(
        router.travel["longitude"],
        router.travel["latitude"],
        s=7,
        color="#8d949c",
        alpha=0.55,
        linewidths=0,
        zorder=2,
    )
    ax.scatter(
        [router.depot_point[0]],
        [router.depot_point[1]],
        marker="*",
        s=180,
        color="#c0392b",
        edgecolor="white",
        linewidth=0.6,
        zorder=6,
        label="Depot",
    )
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_aspect("equal", adjustable="box")
    ax.set_axis_off()

    # Rasterise the road network once.  Drawing ~170k road segments on every
    # GIF frame is far too slow, especially because PillowWriter redraws the
    # whole figure for each frame.
    fig.canvas.draw()
    bbox = ax.get_window_extent()
    x0, y0, width, height = bbox.bounds
    canvas = np.asarray(fig.canvas.buffer_rgba())
    background_image = canvas[
        int(y0) : int(y0 + height),
        int(x0) : int(x0 + width),
        :3,
    ].copy()
    ax.clear()
    ax.imshow(
        background_image,
        extent=(lon_min, lon_max, lat_min, lat_max),
        origin="upper",
        aspect="auto",
        zorder=0,
    )
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_aspect("equal", adjustable="box")
    ax.set_axis_off()
    ax.set_title(
        f"Jadwal kendaraan - {instance.name} ({len(vehicles)} truk)",
        fontsize=12,
        pad=8,
    )

    colormap = plt.get_cmap("tab20" if len(vehicles) <= 20 else "hsv")
    colors = [colormap(i % colormap.N) for i in range(len(vehicles))]
    markers = ax.scatter(
        [],
        [],
        s=64,
        edgecolor="white",
        linewidth=0.5,
        zorder=7,
    )
    markers.set_offsets(np.empty((0, 2)))
    route_lines: list[Line2D] = []
    trail_lines: list[Line2D] = []
    for color in colors:
        route_line = Line2D(
            [], [], color=color, linewidth=1.0, alpha=0.28, zorder=3
        )
        ax.add_line(route_line)
        route_lines.append(route_line)
        line = Line2D([], [], color=color, linewidth=1.2, alpha=0.45, zorder=5)
        ax.add_line(line)
        trail_lines.append(line)

    if len(vehicles) <= 6:
        handles = [
            Line2D(
                [],
                [],
                marker="o",
                linestyle="",
                markerfacecolor=colors[i],
                markeredgecolor="white",
                markersize=7,
                label=vehicle,
            )
            for i, vehicle in enumerate(vehicles)
        ]
        ax.legend(
            handles=handles,
            loc="lower left",
            fontsize=8,
            frameon=True,
            framealpha=0.9,
            ncol=min(3, len(vehicles)),
        )

    time_text = ax.text(
        0.01,
        0.99,
        "",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=11,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "alpha": 0.88, "edgecolor": "#cccccc"},
        zorder=10,
    )
    progress = Rectangle(
        (0.01, 0.945),
        0.0,
        0.008,
        transform=ax.transAxes,
        facecolor="#2563a6",
        edgecolor="none",
        zorder=10,
    )
    ax.add_patch(progress)

    t_end = float(schedule.rows["finish_min"].max())
    frame_times = np.linspace(0.0, max(t_end, 1.0), frames)
    histories: dict[str, list[tuple[float, float]]] = {vehicle: [] for vehicle in vehicles}
    trail_limit = 14 if len(vehicles) <= 6 else 6

    def update(frame_time: float):
        positions: list[tuple[float, float]] = []
        for index, vehicle in enumerate(vehicles):
            seg = _segment_at(
                motion[vehicle],
                motion_starts[vehicle],
                float(frame_time),
            )
            if seg is not None and seg.route is not None:
                route_lines[index].set_data(seg.route.lon, seg.route.lat)
            else:
                route_lines[index].set_data([], [])
            lon, lat = _position_at(
                motion[vehicle],
                motion_starts[vehicle],
                float(frame_time),
                router.depot_point,
            )
            positions.append((lon, lat))
            histories[vehicle].append((lon, lat))
            # Keep a short trail; long trails turn the map into spaghetti.
            if len(histories[vehicle]) > trail_limit:
                histories[vehicle] = histories[vehicle][-trail_limit:]
            trail = histories[vehicle]
            trail_lines[index].set_data(
                [point[0] for point in trail],
                [point[1] for point in trail],
            )
        markers.set_offsets(np.asarray(positions, dtype=float))
        colors_array = np.asarray(colors)[: len(positions)]
        markers.set_facecolors(colors_array)
        time_text.set_text(f"t = {frame_time:5.1f} menit")
        progress.set_width(0.98 * float(frame_time) / max(t_end, 1e-9))
        return [markers, *route_lines, *trail_lines, time_text, progress]

    animation = FuncAnimation(
        fig,
        update,
        frames=frame_times,
        blit=True,
        repeat=False,
    )
    output_gif = Path(output_gif)
    output_gif.parent.mkdir(parents=True, exist_ok=True)
    animation.save(output_gif, writer=PillowWriter(fps=fps), dpi=100)

    if output_preview is not None:
        output_preview = Path(output_preview)
        output_preview.parent.mkdir(parents=True, exist_ok=True)
        preview_time = float(frame_times[len(frame_times) // 2])
        update(preview_time)
        fig.savefig(output_preview, dpi=150, bbox_inches="tight", facecolor="white")

    plt.close(fig)
    return output_gif
