from datetime import date, timedelta


def _register(client, email: str, org_name: str) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Stage1 Admin",
            "organization_name": org_name,
            "country_code": "IN",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def test_stage1_operations_custody_search_notifications_and_isolation(client):
    token_a = _register(client, "s1_a@example.com", "Logistics Alpha")
    token_b = _register(client, "s1_b@example.com", "Logistics Beta")
    h_a = {"Authorization": f"Bearer {token_a}"}
    h_b = {"Authorization": f"Bearer {token_b}"}

    # Create transporter in Org A
    tr_res = client.post(
        "/api/v1/transporters",
        headers=h_a,
        json={
            "name": "Apex Sea Lines",
            "code": "APEX01",
            "mode_capabilities": ["sea", "road"],
            "contact_email": "ops@apex.example.com",
        },
    )
    assert tr_res.status_code == 201, tr_res.text
    tr_id = tr_res.json()["id"]

    # Create shipment with Stage 1 operational fields
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    sh_res = client.post(
        "/api/v1/shipments",
        headers=h_a,
        json={
            "reference_number": "SHP-1001",
            "direction": "import",
            "exporter_name": "HansTech GmbH",
            "importer_name": "Bharat Precision Pvt Ltd",
            "customer_name": "Bharat Precision",
            "origin_country": "Germany",
            "destination_country": "India",
            "expected_delivery_date": yesterday,
            "package_count": 30,
            "gross_weight_kg": "1200.50",
            "net_weight_kg": "1140.00",
            "transporter_id": tr_id,
        },
    )
    assert sh_res.status_code == 201, sh_res.text
    ship = sh_res.json()
    ship_id = ship["id"]
    assert ship["operational_status"] == "draft"
    assert ship["customer_name"] == "Bharat Precision"

    # Initial shipment_created event exists
    ev_list = client.get(f"/api/v1/shipments/{ship_id}/events", headers=h_a)
    assert ev_list.status_code == 200
    assert len(ev_list.json()) == 1

    # Record idempotent dispatch event twice -> creates only 1 event
    ev_payload = {
        "event_type": "dispatched",
        "operational_status": "in_transit",
        "title": "Dispatched from Hamburg Port",
        "location_name": "Hamburg",
        "idempotency_key": "dispatch-shp-1001",
    }
    ev1 = client.post(f"/api/v1/shipments/{ship_id}/events", headers=h_a, json=ev_payload)
    ev2 = client.post(f"/api/v1/shipments/{ship_id}/events", headers=h_a, json=ev_payload)
    assert ev1.status_code == 201
    assert ev2.status_code == 201
    assert ev1.json()["id"] == ev2.json()["id"]

    # Record custody handover with quantity mismatch
    ho_res = client.post(
        f"/api/v1/shipments/{ship_id}/custody",
        headers=h_a,
        json={
            "sender_name": "HansTech Warehouse",
            "sender_role": "shipper",
            "receiver_name": "Apex Sea Lines",
            "receiver_role": "carrier",
            "location_name": "Hamburg Terminal",
            "condition_status": "shortage",
            "quantity_expected": "1000",
            "quantity_received": "960",
            "unit": "units",
            "acknowledgment_type": "signature",
            "acknowledged_by": "M. Weber",
        },
    )
    assert ho_res.status_code == 201, ho_res.text
    ho = ho_res.json()
    assert ho["discrepancy_flag"] is True
    assert ho["verification_status"] == "discrepancy"

    # Org B cannot view Org A custody or events
    assert client.get(f"/api/v1/shipments/{ship_id}/custody", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/shipments/{ship_id}/events", headers=h_b).status_code == 404

    # Custody overview detects anomalies
    cust_ov = client.get("/api/v1/custody/overview", headers=h_a)
    assert cust_ov.status_code == 200
    assert cust_ov.json()["discrepancy_count"] == 1
    assert cust_ov.json()["anomaly_count"] >= 1

    # Global search finds shipment & transporter
    srch = client.get("/api/v1/search?q=SHP-1001", headers=h_a)
    assert srch.status_code == 200
    assert len(srch.json()["shipments"]) == 1
    assert client.get("/api/v1/search?q=SHP-1001", headers=h_b).json()["shipments"] == []

    # Dashboard summary returns enriched KPIs & grounded insights (delay + custody)
    dash = client.get("/api/v1/dashboard/summary?range=30d", headers=h_a)
    assert dash.status_code == 200
    djson = dash.json()
    assert djson["kpi"]["active_shipments"]["value"] == 1
    assert djson["operational_exceptions"]["shipment_delays"] == 1
    assert djson["operational_exceptions"]["custody_gaps"] >= 1
    assert len(djson["insights"]) >= 2

    # Demo seed works and is idempotent
    seed1 = client.post("/api/v1/demo/seed", headers=h_a)
    assert seed1.status_code == 200
    assert seed1.json()["seeded"] is True
    seed2 = client.post("/api/v1/demo/seed", headers=h_a)
    assert seed2.status_code == 200
    assert seed2.json()["seeded"] is False

    # Notifications created by demo seed and readable
    notifs = client.get("/api/v1/notifications", headers=h_a)
    assert notifs.status_code == 200
    assert notifs.json()["unread_count"] >= 1
    nid = notifs.json()["items"][0]["id"]
    assert client.patch(f"/api/v1/notifications/{nid}/read", headers=h_a).status_code == 200
    assert client.post("/api/v1/notifications/read-all", headers=h_a).status_code == 200
    assert client.get("/api/v1/notifications", headers=h_a).json()["unread_count"] == 0

    # Copilot grounded query works
    cop = client.post(
        "/api/v1/copilot/query",
        headers=h_a,
        json={"question": "Which shipments are delayed?"},
    )
    assert cop.status_code == 200
    assert "Confirmed records:" in cop.json()["answer"]

