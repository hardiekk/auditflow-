def _register(client, email: str, org_name: str) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Stage2 Admin",
            "organization_name": org_name,
            "country_code": "IN",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def test_stage2_control_tower_routing_fleet_warehouses_and_isolation(client):
    tok_a = _register(client, "s2_a@example.com", "Stage2 Alpha")
    tok_b = _register(client, "s2_b@example.com", "Stage2 Beta")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # Transporters, Vehicles, Drivers
    t1 = client.post(
        "/api/v1/transporters",
        headers=h_a,
        json={"name": "Primary Carrier", "code": "PRIM1", "mode_capabilities": ["road"]},
    ).json()
    t2 = client.post(
        "/api/v1/transporters",
        headers=h_a,
        json={"name": "Sub Carrier", "code": "SUB1", "mode_capabilities": ["road"]},
    ).json()

    veh = client.post(
        "/api/v1/vehicles",
        headers=h_a,
        json={"transporter_id": t1["id"], "registration_no": "MH-12-TR-1001", "capacity_kg": 18000},
    )
    assert veh.status_code == 201
    drv = client.post(
        "/api/v1/drivers",
        headers=h_a,
        json={"transporter_id": t1["id"], "full_name": "Amit Deshmukh"},
    )
    assert drv.status_code == 201

    # Shipment
    sh = client.post(
        "/api/v1/shipments",
        headers=h_a,
        json={
            "reference_number": "CT-2001",
            "direction": "export",
            "exporter_name": "Pune Auto Ltd",
            "importer_name": "Mumbai Port Exports",
            "origin_country": "Pune",
            "destination_country": "Mumbai",
            "transport_mode": "road",
            "transporter_id": t1["id"],
        },
    ).json()
    sid = sh["id"]

    # Transport leg + subcontracting
    leg = client.post(
        f"/api/v1/shipments/{sid}/legs",
        headers=h_a,
        json={
            "sequence_no": 1,
            "mode": "road",
            "transporter_id": t1["id"],
            "vehicle_id": veh.json()["id"],
            "driver_id": drv.json()["id"],
            "origin_name": "Pune",
            "destination_name": "Mumbai",
        },
    )
    assert leg.status_code == 201

    sub = client.post(
        "/api/v1/subcontracts",
        headers=h_a,
        json={
            "shipment_id": sid,
            "leg_id": leg.json()["id"],
            "primary_transporter_id": t1["id"],
            "subcontracted_transporter_id": t2["id"],
            "notes": "Handed off due to breakdown",
        },
    )
    assert sub.status_code == 201
    assert sub.json()["unauthorized_flag"] is True

    app_res = client.patch(
        f"/api/v1/subcontracts/{sub.json()['id']}/approve",
        headers=h_a,
        json={"approval_status": "approved"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["unauthorized_flag"] is False

    # Facility + Auto Geofence + Dock Session
    fac = client.post(
        "/api/v1/facilities",
        headers=h_a,
        json={
            "name": "Mumbai JNPT Hub",
            "code": "JNPT01",
            "facility_type": "port",
            "lat": 18.95,
            "lng": 72.95,
            "geofence_radius_m": 2000,
        },
    )
    assert fac.status_code == 201

    ds = client.post(
        "/api/v1/dock-sessions",
        headers=h_a,
        json={
            "facility_id": fac.json()["id"],
            "shipment_id": sid,
            "dock_code": "D1",
            "waiting_minutes": 95,
            "delay_cause": "Gate congestion",
            "status": "docked",
        },
    )
    assert ds.status_code == 201
    delays = client.get("/api/v1/delays/analytics", headers=h_a)
    assert delays.status_code == 200
    assert delays.json()["sla_breaches"] == 1

    # Route planning & saving
    plan = client.post(
        "/api/v1/routes/plan",
        headers=h_a,
        json={
            "shipment_id": sid,
            "origin_name": "Pune",
            "destination_name": "Mumbai",
            "origin_lat": 18.5204,
            "origin_lng": 73.8567,
            "destination_lat": 18.95,
            "destination_lng": 72.95,
            "stops": [{"location_name": "Lonavala", "lat": 18.75, "lng": 73.40}],
            "transport_mode": "road",
            "save_strategy": "fastest",
        },
    )
    assert plan.status_code == 200
    assert len(plan.json()["options"]) == 3
    assert plan.json()["saved_route_id"] is not None

    # Location ping triggering geofence entry at JNPT
    ping_ok = client.post(
        f"/api/v1/shipments/{sid}/locations",
        headers=h_a,
        json={
            "lat": 18.951,
            "lng": 72.951,
            "speed_kmh": 25,
            "source_type": "manual",
            "idempotency_key": "ping-1",
        },
    )
    assert ping_ok.status_code == 201
    assert any("geofence" in a.lower() for a in ping_ok.json()["alerts"])

    # Location ping far off corridor -> route deviation alert
    ping_dev = client.post(
        f"/api/v1/shipments/{sid}/locations",
        headers=h_a,
        json={
            "lat": 21.5,
            "lng": 76.0,
            "speed_kmh": 55,
            "source_type": "manual",
            "idempotency_key": "ping-2",
        },
    )
    assert ping_dev.status_code == 201
    assert ping_dev.json()["observation"]["deviation_flag"] is True
    assert any("deviation" in a.lower() for a in ping_dev.json()["alerts"])

    # Control Tower summary & tenant isolation
    ct_a = client.get("/api/v1/control-tower/summary", headers=h_a)
    assert ct_a.status_code == 200
    assert ct_a.json()["counts"]["route_deviations"] == 1
    ct_b = client.get("/api/v1/control-tower/summary", headers=h_b)
    assert ct_b.status_code == 200
    assert ct_b.json()["counts"]["monitored_shipments"] == 0

