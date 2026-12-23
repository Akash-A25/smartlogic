import math
import re

import folium
import pandas as pd


SUPPORTED_MODES = ("Drone", "Bike", "Van", "Truck", "Air Cargo", "Ship", "Car")
SPEED_KMPH = {
    "Van": 40, "Truck": 35, "Bike": 30, "Drone": 55, "Car": 45,
    "Air Cargo": 600, "Ship": 30,
}
COST_PER_KM = {
    "Van": 6.4, "Truck": 9.0, "Bike": 3.0, "Drone": 4.0, "Car": 7.0,
    "Air Cargo": 40.0, "Ship": 5.0,
}
HUBS = {
    "HUB-LUC": ("Lucknow", 26.8467, 80.9462),
    "HUB-CHE": ("Chennai", 13.0827, 80.2707),
    "HUB-BLR": ("Bengaluru", 12.9716, 77.5946),
    "HUB-MAD": ("Madurai", 9.9252, 78.1198),
    "HUB-AMD": ("Ahmedabad", 23.0225, 72.5714),
    "HUB-DEL": ("Delhi", 28.6139, 77.2090),
    "HUB-CHD": ("Chandigarh", 30.7333, 76.7794),
    "HUB-GGN": ("Gurugram", 28.4595, 77.0266),
    "HUB-HYD": ("Hyderabad", 17.3850, 78.4867),
    "HUB-GAU": ("Guwahati", 26.1445, 91.7362),
    "HUB-MUM": ("Mumbai", 19.0760, 72.8777),
    "HUB-BBI": ("Bhubaneswar", 20.2961, 85.8245),
    "HUB-NAG": ("Nagpur", 21.1458, 79.0882),
    "HUB-PUN": ("Pune", 18.5204, 73.8567),
    "HUB-KOC": ("Kochi", 9.9312, 76.2673),
    "HUB-CBE": ("Coimbatore", 11.0168, 76.9558),
    "HUB-VIS": ("Visakhapatnam", 17.6868, 83.2185),
    "HUB-JAI": ("Jaipur", 26.9124, 75.7873),
    "HUB-KOL": ("Kolkata", 22.5726, 88.3639),
    "HUB-MYS": ("Mysuru", 12.2958, 76.6394),
}


def _as_float(value, default=0.0):
    if value is None:
        return float(default)
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", "").strip())
        if not match:
            return float(default)
        number = float(match.group())
        if "g" in value.lower() and "kg" not in value.lower():
            number /= 1000.0
        return number
    try:
        number = float(value)
        return number if pd.notna(number) else float(default)
    except (TypeError, ValueError):
        return float(default)


def _hub_origin(orders, hub_code):
    hub = HUBS.get(str(hub_code).strip().upper())
    if hub is not None:
        return (float(hub[1]), float(hub[2]))
    if orders is None or getattr(orders, "empty", True):
        return (0.0, 0.0)
    candidates = orders
    if "origin_hub" in candidates.columns:
        matched = candidates[
            candidates["origin_hub"].astype(str).str.strip().str.upper()
            == str(hub_code).strip().upper()
        ]
        if not matched.empty:
            candidates = matched
    if "origin_city" in candidates.columns and "destination_city" in candidates.columns:
        same_city = candidates[
            candidates["origin_city"].astype(str).str.strip().str.casefold()
            == candidates["destination_city"].astype(str).str.strip().str.casefold()
        ]
        if not same_city.empty:
            candidates = same_city
    for _, row in candidates.iterrows():
        lat = _as_float(row.get("destination_lat"), float("nan"))
        lon = _as_float(row.get("destination_lon"), float("nan"))
        if pd.notna(lat) and pd.notna(lon):
            return (lat, lon)
    return (0.0, 0.0)


def haversine(a, b):
    lat1, lon1 = map(math.radians, (a[0], a[1]))
    lat2, lon2 = map(math.radians, (b[0], b[1]))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    value = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(value)))


def route_length(order, points):
    return sum(
        haversine(points[order[i]], points[order[i + 1]])
        for i in range(len(order) - 1)
    )


def nearest_neighbour(points):
    remaining = set(range(1, len(points)))
    route = [0]
    while remaining:
        next_index = min(
            remaining,
            key=lambda index: haversine(points[route[-1]], points[index]),
        )
        route.append(next_index)
        remaining.remove(next_index)
    return route + [0]


def two_opt(route, points):
    best = route
    improved = True
    while improved:
        improved = False
        for i in range(1, len(best) - 2):
            for j in range(i + 1, len(best) - 1):
                candidate = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                if route_length(candidate, points) < route_length(best, points) - 1e-9:
                    best = candidate
                    improved = True
    return best


def usable_range_km(max_range, battery_pct, health_pct, reserve_pct):
    available = max(_as_float(battery_pct) - _as_float(reserve_pct), 0.0) / 100.0
    return _as_float(max_range) * available * (_as_float(health_pct) / 100.0)


def pick(row, names, default):
    for name in names:
        if name in row.index and pd.notna(row[name]):
            return _as_float(row[name], default)
    return float(default)


def available_vehicles(fleet, mode):
    if fleet is None:
        return pd.DataFrame()
    result = fleet.copy()
    if "vehicle_type" in result.columns:
        result = result[
            result["vehicle_type"].astype(str).str.strip().str.casefold()
            == str(mode).strip().casefold()
        ]
    if "fleet_status" in result.columns:
        unavailable = {"maintenance", "under maintenance", "out of service", "retired"}
        result = result[
            ~result["fleet_status"].astype(str).str.strip().str.casefold().isin(unavailable)
        ]
    return result.reset_index(drop=True)


def _sequence_distance(sequence, points, multiplier):
    total = 0.0
    for i in range(len(sequence) - 1):
        total += haversine(points[sequence[i]], points[sequence[i + 1]]) * multiplier
    return total


def optimize_route(orders, vehicle, telemetry=None, battery_reserve_pct=20.0):
    if orders is None:
        orders = pd.DataFrame()
    if vehicle is None:
        raise ValueError("A vehicle must be selected")

    mode = str(vehicle.get("vehicle_type", "")).strip()
    hub_code = str(vehicle.get("hub_code", "")).strip()
    capacity = max(_as_float(vehicle.get("capacity_kg"), 0.0), 0.0)
    max_range = max(_as_float(vehicle.get("max_range_km"), 0.0), 0.0)
    speed = _as_float(vehicle.get("avg_speed_kmph"), 40.0)
    if speed <= 0:
        speed = 40.0

    pending = orders.copy()
    if "transport_mode" in pending.columns:
        pending = pending[
            pending["transport_mode"].astype(str).str.strip().str.casefold()
            == mode.casefold()
        ]
    if "origin_hub" in pending.columns and hub_code:
        at_hub = pending[
            pending["origin_hub"].astype(str).str.strip().str.upper()
            == hub_code.upper()
        ]
        if not at_hub.empty:
            pending = at_hub
    if "order_status" in pending.columns:
        pending_status = pending[
            pending["order_status"].astype(str).str.strip().str.casefold() == "pending"
        ]
        if not pending_status.empty:
            pending = pending_status

    origin = _hub_origin(pending, hub_code)
    multiplier = 1.0 if mode.casefold() == "drone" else 1.25
    effective_range = max_range
    battery_end = 100.0
    battery_health = 100.0
    if mode.casefold() == "drone" and telemetry is not None:
        telemetry_rows = telemetry
        vehicle_id = str(vehicle.get("vehicle_id", "")).strip()
        if "drone_id" in telemetry_rows.columns and vehicle_id:
            matching = telemetry_rows[
                telemetry_rows["drone_id"].astype(str).str.strip() == vehicle_id
            ]
            if not matching.empty:
                telemetry_rows = matching
        if not telemetry_rows.empty:
            row = telemetry_rows.iloc[0]
            battery_end = _as_float(row.get("battery_end_pct"), 100.0)
            battery_health = _as_float(row.get("battery_health_pct"), 100.0)
            effective_range = usable_range_km(
                max_range, battery_end, battery_health, battery_reserve_pct
            )

    assigned = []
    unassigned = []
    payload = 0.0
    for _, row in pending.iterrows():
        lat = _as_float(row.get("destination_lat"), float("nan"))
        lon = _as_float(row.get("destination_lon"), float("nan"))
        weight = max(_as_float(row.get("package_weight"), 0.0), 0.0)
        if pd.isna(lat) or pd.isna(lon):
            unassigned.append({
                "order_id": str(row.get("order_id", "")),
                "reason": "Missing destination coordinates",
            })
        elif capacity > 0 and payload + weight > capacity:
            unassigned.append({
                "order_id": str(row.get("order_id", "")),
                "reason": "Exceeds vehicle payload capacity",
            })
        else:
            payload += weight
            assigned.append((lat, lon, weight, row))

    points = [origin] + [(lat, lon) for lat, lon, _, _ in assigned]
    remaining = set(range(1, len(points)))
    sequence = [0]
    while remaining:
        current = sequence[-1]
        next_index = min(
            remaining,
            key=lambda index: haversine(points[current], points[index]),
        )
        sequence.append(next_index)
        remaining.remove(next_index)

    improved = True
    while improved:
        improved = False
        for i in range(1, len(sequence) - 1):
            for j in range(i + 1, len(sequence)):
                candidate = sequence[:i] + sequence[i:j + 1][::-1] + sequence[j + 1:]
                if (
                    _sequence_distance(candidate, points, multiplier) + 1e-9
                    < _sequence_distance(sequence, points, multiplier)
                ):
                    sequence = candidate
                    improved = True

    distance = _sequence_distance(sequence, points, multiplier)
    if len(sequence) > 1:
        distance += haversine(points[sequence[-1]], origin) * multiplier

    stops = []
    last_index = 0
    for route_seq, point_index in enumerate(sequence[1:], start=1):
        leg = haversine(points[last_index], points[point_index]) * multiplier
        lat, lon, weight, row = assigned[point_index - 1]
        stops.append({
            "route_seq": route_seq,
            "order_id": str(row.get("order_id", "")),
            "label": str(row.get("destination_city", "")),
            "lat": lat,
            "lon": lon,
            "leg_km": leg,
            "weight_kg": weight,
        })
        last_index = point_index

    checks = [
        {
            "name": "Payload capacity",
            "ok": capacity <= 0 or payload <= capacity + 1e-9,
            "detail": f"{payload:.1f} kg used of {capacity:.1f} kg",
        },
        {
            "name": "Vehicle range",
            "ok": effective_range <= 0 or distance <= effective_range + 1e-9,
            "detail": f"{distance:.1f} km estimated of {effective_range:.1f} km available",
        },
    ]
    feasible = all(check["ok"] for check in checks)
    return {
        "origin": {"lat": origin[0], "lon": origin[1], "hub_code": hub_code},
        "stops": stops,
        "unassigned": unassigned,
        "distance_km": distance,
        "payload_kg": payload,
        "capacity_kg": capacity,
        "range_km": effective_range,
        "speed_kmph": speed,
        "feasible": feasible,
        "error": None if feasible else "The route exceeds one or more vehicle constraints.",
        "checks": checks,
        "mode": mode,
        "battery_end_pct": battery_end,
        "battery_health_pct": battery_health,
    }


def build_route_map(plan):
    origin = plan["origin"]
    center = (origin["lat"], origin["lon"])
    route_map = folium.Map(location=center, zoom_start=6, tiles="OpenStreetMap")
    folium.Marker(
        center,
        tooltip=f"Hub {origin.get('hub_code', '')}",
        icon=folium.Icon(color="green", icon="home", prefix="fa"),
    ).add_to(route_map)
    route_points = [center]
    for stop in plan["stops"]:
        position = (stop["lat"], stop["lon"])
        route_points.append(position)
        folium.Marker(
            position,
            tooltip=f'{stop["route_seq"]}. {stop["order_id"]}',
            popup=stop["label"],
        ).add_to(route_map)
    route_points.append(center)
    folium.PolyLine(route_points, color="#2563eb", weight=4, opacity=0.9).add_to(route_map)
    route_map.fit_bounds(route_points)
    return route_map
