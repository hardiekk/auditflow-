import math
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings

KNOWN_LOCATIONS: dict[str, tuple[float, float]] = {
    "mumbai": (19.0760, 72.8777),
    "jnpt": (18.9500, 72.9500),
    "pune": (18.5204, 73.8567),
    "delhi": (28.6139, 77.2090),
    "chennai": (13.0827, 80.2707),
    "bengaluru": (12.9716, 77.5946),
    "ahmedabad": (23.0225, 72.5714),
    "india": (20.5937, 78.9629),
    "hamburg": (53.5511, 9.9937),
    "frankfurt": (50.1109, 8.6821),
    "germany": (51.1657, 10.4515),
    "rotterdam": (51.9244, 4.4777),
    "stockholm": (59.3293, 18.0686),
    "sweden": (60.1282, 18.6435),
    "tokyo": (35.6762, 139.6503),
    "japan": (36.2048, 138.2529),
    "singapore": (1.3521, 103.8198),
    "shanghai": (31.2304, 121.4737),
    "china": (35.8617, 104.1954),
    "dubai": (25.2048, 55.2708),
    "london": (51.5072, -0.1276),
    "new york": (40.7128, -74.0060),
    "los angeles": (34.0522, -118.2437),
    "vietnam": (14.0583, 108.2772),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _decode_google_polyline(encoded: str) -> list[list[float]]:
    """Decode Google Maps encoded polyline string into [[lat, lng], ...]."""
    points: list[list[float]] = []
    index = 0
    lat = 0
    lng = 0
    length = len(encoded)
    while index < length:
        for is_lng in (False, True):
            result = 0
            shift = 0
            while index < length:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if (result & 1) else (result >> 1)
            if is_lng:
                lng += delta
            else:
                lat += delta
        points.append([round(lat / 1e5, 6), round(lng / 1e5, 6)])
    return points


@dataclass
class GeocodeOutcome:
    lat: float
    lng: float
    source: str  # curated_hub, google_maps_geocoding, deterministic_fallback
    error: str | None = None


def geocode_address(
    name: str,
    lat: float | None = None,
    lng: float | None = None,
    *,
    prefer_google: bool = False,
) -> GeocodeOutcome:
    if lat is not None and lng is not None:
        return GeocodeOutcome(lat=float(lat), lng=float(lng), source="explicit_coordinates")

    key = name.strip().lower()
    settings = get_settings()

    if prefer_google and settings.GOOGLE_MAPS_API_KEY:
        try:
            with httpx.Client(timeout=8) as client:
                resp = client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": name, "key": settings.GOOGLE_MAPS_API_KEY},
                )
                resp.raise_for_status()
                payload = resp.json()
                results = payload.get("results", [])
                if results:
                    loc = results[0]["geometry"]["location"]
                    return GeocodeOutcome(
                        lat=float(loc["lat"]),
                        lng=float(loc["lng"]),
                        source="google_maps_geocoding",
                    )
        except Exception as exc:
            err = f"Google Geocoding failed: {exc}"
        else:
            err = None
    else:
        err = None

    for known, coords in KNOWN_LOCATIONS.items():
        if known in key:
            return GeocodeOutcome(lat=coords[0], lng=coords[1], source="curated_hub", error=err)

    if settings.GOOGLE_MAPS_API_KEY and not prefer_google:
        try:
            with httpx.Client(timeout=8) as client:
                resp = client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": name, "key": settings.GOOGLE_MAPS_API_KEY},
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
                if results:
                    loc = results[0]["geometry"]["location"]
                    return GeocodeOutcome(
                        lat=float(loc["lat"]),
                        lng=float(loc["lng"]),
                        source="google_maps_geocoding",
                    )
        except Exception as exc:
            err = f"Google Geocoding failed: {exc}"

    h = sum(ord(c) for c in key)
    return GeocodeOutcome(
        lat=round(15.0 + (h % 35), 4),
        lng=round(10.0 + ((h * 7) % 110), 4),
        source="deterministic_fallback",
        error=err,
    )


def resolve_coordinates(name: str, lat: float | None = None, lng: float | None = None) -> tuple[float, float]:
    out = geocode_address(name, lat, lng)
    return out.lat, out.lng


def compute_google_route(
    pts: list[list[float]],
    *,
    avoid_tolls: bool = False,
) -> dict[str, Any] | None:
    """Call Google Maps Routes API v2 (`computeRoutes`) when GOOGLE_MAPS_API_KEY is configured."""
    settings = get_settings()
    if not settings.GOOGLE_MAPS_API_KEY or len(pts) < 2:
        return None
    url = "https://routes.googleapis.com/directions/v2:computeRoutes"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": "routes.duration,routes.staticDuration,routes.distanceMeters,routes.polyline.encodedPolyline",
    }
    intermediates = [
        {"location": {"latLng": {"latitude": p[0], "longitude": p[1]}}}
        for p in pts[1:-1]
    ]
    body: dict[str, Any] = {
        "origin": {"location": {"latLng": {"latitude": pts[0][0], "longitude": pts[0][1]}}},
        "destination": {"location": {"latLng": {"latitude": pts[-1][0], "longitude": pts[-1][1]}}},
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
        "routeModifiers": {"avoidTolls": avoid_tolls},
    }
    if intermediates:
        body["intermediates"] = intermediates

    try:
        with httpx.Client(timeout=8) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            routes = resp.json().get("routes", [])
            if not routes:
                return None
            r0 = routes[0]
            dist_km = round(float(r0.get("distanceMeters", 0)) / 1000.0, 1)
            dur_s = int(str(r0.get("duration", "0s")).rstrip("s") or "0")
            static_s = int(str(r0.get("staticDuration", f"{dur_s}s")).rstrip("s") or "0")
            encoded = r0.get("polyline", {}).get("encodedPolyline")
            decoded = _decode_google_polyline(encoded) if encoded else pts
            return {
                "distance_km": dist_km,
                "duration_min": round(dur_s / 60.0, 0),
                "static_duration_min": round(static_s / 60.0, 0),
                "traffic_delay_min": max(0.0, round((dur_s - static_s) / 60.0, 1)),
                "polyline": decoded or pts,
                "provider_used": "google_maps_routes_v2",
                "traffic_aware": True,
            }
    except Exception:
        return None


def compute_osrm_route(pts: list[list[float]]) -> dict[str, Any] | None:
    """Call configurable OSRM routing fallback when enabled outside test offline runs."""
    settings = get_settings()
    if not settings.OSRM_ENABLED or settings.APP_ENV == "test" or not settings.OSRM_BASE_URL or len(pts) < 2:
        return None
    coords_str = ";".join(f"{p[1]},{p[0]}" for p in pts)
    url = f"{settings.OSRM_BASE_URL.rstrip('/')}/route/v1/driving/{coords_str}"
    try:
        with httpx.Client(timeout=4) as client:
            resp = client.get(url, params={"overview": "full", "geometries": "geojson"})
            resp.raise_for_status()
            data = resp.json()
            routes = data.get("routes", [])
            if not routes:
                return None
            r0 = routes[0]
            geom = r0.get("geometry", {}).get("coordinates", [])
            poly = [[c[1], c[0]] for c in geom] if geom else pts
            return {
                "distance_km": round(float(r0.get("distance", 0)) / 1000.0, 1),
                "duration_min": round(float(r0.get("duration", 0)) / 60.0, 0),
                "polyline": poly,
                "provider_used": "osrm_fallback",
                "traffic_aware": False,
            }
    except Exception:
        return None


def _optimize_stop_order(
    origin: tuple[float, float], stops: list[dict[str, Any]], dest: tuple[float, float]
) -> list[dict[str, Any]]:
    """Nearest-neighbor stop ordering for multi-stop route optimization."""
    if len(stops) <= 1:
        return stops
    remaining = list(stops)
    ordered: list[dict[str, Any]] = []
    cur = origin
    while remaining:
        best_idx = min(
            range(len(remaining)),
            key=lambda i: haversine_km(cur[0], cur[1], remaining[i]["lat"], remaining[i]["lng"]),
        )
        nxt = remaining.pop(best_idx)
        ordered.append(nxt)
        cur = (nxt["lat"], nxt["lng"])
    return ordered


@dataclass
class RouteOption:
    strategy: str
    name: str
    distance_km: float
    duration_min: float
    estimated_cost: float
    stops: list[dict[str, Any]]
    polyline: list[list[float]]
    provider_used: str
    suitability: str
    assumptions: dict[str, Any]


def plan_and_compare_routes(
    *,
    origin_name: str,
    destination_name: str,
    origin_coords: tuple[float, float] | None = None,
    destination_coords: tuple[float, float] | None = None,
    stops: list[dict[str, Any]] | None = None,
    transport_mode: str = "road",
    vehicle_type: str = "truck",
) -> list[RouteOption]:
    """Generate comparable Fastest, Shortest, and Cost-Efficient routes across Google Maps / OSRM / Haversine."""
    o_lat, o_lng = origin_coords or resolve_coordinates(origin_name)
    d_lat, d_lng = destination_coords or resolve_coordinates(destination_name)

    resolved_stops: list[dict[str, Any]] = []
    for idx, st in enumerate(stops or []):
        slat, slng = resolve_coordinates(st["location_name"], st.get("lat"), st.get("lng"))
        resolved_stops.append(
            {
                "sequence_no": idx + 1,
                "location_name": st["location_name"],
                "stop_type": st.get("stop_type", "waypoint"),
                "lat": slat,
                "lng": slng,
            }
        )

    optimized_stops = _optimize_stop_order((o_lat, o_lng), resolved_stops, (d_lat, d_lng))

    mode_speeds = {"road": 58.0, "rail": 48.0, "sea": 34.0, "air": 720.0, "multimodal": 50.0}
    mode_detour = {"road": 1.22, "rail": 1.18, "sea": 1.28, "air": 1.03, "multimodal": 1.20}
    mode_cost_per_km = {"road": 1.45, "rail": 0.95, "sea": 0.55, "air": 4.20, "multimodal": 1.25}

    base_speed = mode_speeds.get(transport_mode, 55.0)
    detour = mode_detour.get(transport_mode, 1.2)
    cost_rate = mode_cost_per_km.get(transport_mode, 1.4)
    if vehicle_type in {"container_trailer", "vessel"}:
        cost_rate *= 1.15

    def _pts_for(stop_list: list[dict[str, Any]]) -> list[list[float]]:
        pts: list[list[float]] = [[o_lat, o_lng]]
        for s in stop_list:
            pts.append([s["lat"], s["lng"]])
        pts.append([d_lat, d_lng])
        return pts

    # Try external routing providers ONLY for road freight; fall back cleanly to OSRM then Haversine
    direct_pts = _pts_for(resolved_stops)
    opt_pts = _pts_for(optimized_stops)

    google_fast = compute_google_route(direct_pts, avoid_tolls=False) if transport_mode == "road" else None
    google_cost = compute_google_route(opt_pts, avoid_tolls=True) if transport_mode == "road" else None
    osrm_fast = compute_osrm_route(direct_pts) if (transport_mode == "road" and google_fast is None) else None
    osrm_opt = compute_osrm_route(opt_pts) if (transport_mode == "road" and google_cost is None) else None

    def _compute_path_metrics(
        stop_list: list[dict[str, Any]],
        factor_dist: float,
        factor_speed: float,
        toll_pct: float,
        ext_res: dict[str, Any] | None,
    ) -> tuple[float, float, float, list[list[float]], str, dict[str, Any]]:
        pts = _pts_for(stop_list)
        if ext_res is not None:
            dist_km = ext_res["distance_km"]
            dur_min = ext_res["duration_min"] + len(stop_list) * 45.0
            est_cost = round(dist_km * cost_rate * (1.0 + toll_pct), 2)
            return (
                dist_km,
                dur_min,
                est_cost,
                ext_res["polyline"],
                ext_res["provider_used"],
                {
                    "mode": transport_mode,
                    "provider": ext_res["provider_used"],
                    "traffic_aware": ext_res.get("traffic_aware", False),
                    "traffic_delay_min": ext_res.get("traffic_delay_min", 0.0),
                    "toll_overhead_pct": int(toll_pct * 100),
                    "stop_dwell_min": 45,
                },
            )

        raw_km = 0.0
        for i in range(len(pts) - 1):
            raw_km += haversine_km(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])

        dist_km = round(raw_km * detour * factor_dist, 1)
        speed = base_speed * factor_speed
        dur_min = round((dist_km / max(speed, 1.0)) * 60.0 + len(stop_list) * 45.0, 0)
        est_cost = round(dist_km * cost_rate * (1.0 + toll_pct), 2)
        return (
            dist_km,
            dur_min,
            est_cost,
            pts,
            "local_haversine_fallback",
            {
                "mode": transport_mode,
                "provider": "local_haversine_fallback",
                "traffic_aware": False,
                "avg_speed_kmh": round(speed, 1),
                "toll_overhead_pct": int(toll_pct * 100),
                "stop_dwell_min": 45,
                "note": "Fallback geodesic estimate; live traffic not queried.",
            },
        )

    d_fast, t_fast, c_fast, p_fast, prov_fast, assump_fast = _compute_path_metrics(
        resolved_stops, 1.04, 1.12, 0.14, google_fast or osrm_fast
    )
    d_short, t_short, c_short, p_short, prov_short, assump_short = _compute_path_metrics(
        optimized_stops, 0.96, 0.96, 0.08, osrm_opt
    )
    d_cost, t_cost, c_cost, p_cost, prov_cost, assump_cost = _compute_path_metrics(
        optimized_stops, 1.00, 0.90, 0.02, google_cost or osrm_opt
    )

    return [
        RouteOption(
            strategy="fastest",
            name=f"Fastest Corridor ({origin_name} → {destination_name})",
            distance_km=d_fast,
            duration_min=t_fast,
            estimated_cost=c_fast,
            stops=resolved_stops,
            polyline=p_fast,
            provider_used=prov_fast,
            suitability="Recommended for time-critical & express SLAs.",
            assumptions=assump_fast,
        ),
        RouteOption(
            strategy="shortest",
            name=f"Shortest Distance ({origin_name} → {destination_name})",
            distance_km=d_short,
            duration_min=t_short,
            estimated_cost=c_short,
            stops=optimized_stops,
            polyline=p_short,
            provider_used=prov_short,
            suitability="Nearest-neighbor multi-stop ordering minimizing total kilometers.",
            assumptions=assump_short,
        ),
        RouteOption(
            strategy="cost_efficient",
            name=f"Cost-Efficient Route ({origin_name} → {destination_name})",
            distance_km=d_cost,
            duration_min=t_cost,
            estimated_cost=c_cost,
            stops=optimized_stops,
            polyline=p_cost,
            provider_used=prov_cost,
            suitability="Avoids tolls where supported and minimizes fuel overhead.",
            assumptions=assump_cost,
        ),
    ]
