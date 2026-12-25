from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.integrations.routing.service import haversine_km
from app.models.fleet_routing import (
    DockSession,
    Geofence,
    LocationObservation,
    Route,
    TransportLeg,
)
from app.models.operations import ShipmentEvent
from app.models.shipment import Shipment
from app.models.system import Notification


def point_to_polyline_distance_km(lat: float, lng: float, polyline: list[list[float]]) -> float | None:
    """Approximate shortest great-circle distance (km) from (lat, lng) to a polyline."""
    if not polyline:
        return None
    if len(polyline) == 1:
        return round(haversine_km(lat, lng, polyline[0][0], polyline[0][1]), 2)

    min_d = float("inf")
    for i in range(len(polyline) - 1):
        a_lat, a_lng = polyline[i][0], polyline[i][1]
        b_lat, b_lng = polyline[i + 1][0], polyline[i + 1][1]
        # Sample segment cleanly (10 steps) for stable geodesic approximation
        for step in range(11):
            t = step / 10.0
            s_lat = a_lat + t * (b_lat - a_lat)
            s_lng = a_lng + t * (b_lng - a_lng)
            d = haversine_km(lat, lng, s_lat, s_lng)
            if d < min_d:
                min_d = d
    return round(min_d, 2) if min_d != float("inf") else None


def evaluate_location_observation(
    db: Session,
    *,
    shipment: Shipment,
    obs: LocationObservation,
    deviation_threshold_km: float = 25.0,
) -> list[str]:
    """Check route deviation and geofence entry for an incoming location observation."""
    alerts: list[str] = []

    active_route = (
        db.query(Route)
        .filter(
            Route.organization_id == shipment.organization_id,
            Route.shipment_id == shipment.id,
            Route.is_active.is_(True),
        )
        .order_by(Route.created_at.desc())
        .first()
    )
    if active_route and active_route.polyline_json:
        dev_km = point_to_polyline_distance_km(obs.lat, obs.lng, active_route.polyline_json)
        obs.deviation_km = dev_km
        if dev_km is not None and dev_km > deviation_threshold_km:
            obs.deviation_flag = True
            alerts.append(f"Route deviation detected: {dev_km} km off planned corridor.")
            db.add(
                ShipmentEvent(
                    organization_id=shipment.organization_id,
                    shipment_id=shipment.id,
                    event_type="route_deviation",
                    title=f"Route deviation ({dev_km} km off planned route)",
                    description=f"Observed at ({obs.lat:.4f}, {obs.lng:.4f}) via {obs.source_type}.",
                    location_name=obs.location_name,
                    occurred_at=obs.observed_at,
                    source_type=obs.source_type,
                )
            )
            if shipment.assigned_operator_id:
                db.add(
                    Notification(
                        organization_id=shipment.organization_id,
                        user_id=shipment.assigned_operator_id,
                        title=f"{shipment.reference_number}: Route deviation ({dev_km} km)",
                        message=f"Location ping deviated {dev_km} km from active route.",
                        link="/control-tower",
                        is_read=False,
                    )
                )

    geofences = (
        db.query(Geofence)
        .filter(
            Geofence.organization_id == shipment.organization_id,
            Geofence.is_active.is_(True),
        )
        .all()
    )
    for gf in geofences:
        dist_m = haversine_km(obs.lat, obs.lng, gf.center_lat, gf.center_lng) * 1000.0
        if dist_m <= gf.radius_meters and gf.trigger_on_enter:
            alerts.append(f"Entered geofence '{gf.name}' ({round(dist_m)}m from center).")
            db.add(
                ShipmentEvent(
                    organization_id=shipment.organization_id,
                    shipment_id=shipment.id,
                    event_type="geofence_enter",
                    title=f"Entered geofence: {gf.name}",
                    description=f"Distance to center: {round(dist_m)} m.",
                    location_name=gf.name,
                    occurred_at=obs.observed_at,
                    source_type=obs.source_type,
                )
            )

    return alerts


def predict_shipment_eta(
    *,
    shipment: Shipment,
    latest_obs: LocationObservation | None,
    route: Route | None,
    legs: list[TransportLeg],
    dock_sessions: list[DockSession],
) -> dict[str, Any]:
    """Deterministic ETA prediction combining remaining route distance, speed, and dock dwell."""
    now = datetime.now(UTC)
    planned_eta = (
        datetime.combine(shipment.expected_delivery_date, datetime.min.time(), tzinfo=UTC)
        if shipment.expected_delivery_date
        else None
    )

    total_km = route.total_distance_km if route else sum(leg.distance_km or 0.0 for leg in legs)
    remaining_km = total_km

    if latest_obs and route and route.destination_json:
        d_lat = route.destination_json.get("lat")
        d_lng = route.destination_json.get("lng")
        if d_lat is not None and d_lng is not None:
            remaining_km = round(haversine_km(latest_obs.lat, latest_obs.lng, float(d_lat), float(d_lng)), 1)

    avg_speed = 52.0 if shipment.transport_mode == "road" else (700.0 if shipment.transport_mode == "air" else 34.0)
    if latest_obs and latest_obs.speed_kmh and latest_obs.speed_kmh > 5:
        avg_speed = latest_obs.speed_kmh

    dock_delay_min = sum(ds.waiting_minutes for ds in dock_sessions if ds.waiting_minutes > 60)
    remaining_hours = (remaining_km / max(avg_speed, 1.0)) + (dock_delay_min / 60.0)
    predicted_eta = now + timedelta(hours=remaining_hours) if remaining_km > 0 else planned_eta

    delay_risk = "low"
    if shipment.operational_status == "delayed":
        delay_risk = "high"
    elif planned_eta and predicted_eta and predicted_eta > planned_eta + timedelta(hours=6):
        delay_risk = "high"
    elif dock_delay_min > 60 or (latest_obs and latest_obs.deviation_flag):
        delay_risk = "medium"

    return {
        "planned_eta": planned_eta.isoformat() if planned_eta else None,
        "predicted_eta": predicted_eta.isoformat() if predicted_eta else None,
        "remaining_distance_km": round(max(0.0, remaining_km), 1),
        "completed_distance_km": round(max(0.0, total_km - remaining_km), 1) if total_km else 0.0,
        "delay_risk": delay_risk,
        "basis": "Deterministic calculation from remaining geodesic distance, speed, and dock dwell.",
    }
