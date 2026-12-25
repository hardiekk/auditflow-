import hashlib
import hmac

from fastapi.testclient import TestClient


def _register(client: TestClient, org_name: str, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": org_name,
            "country_code": "IN",
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Master Admin",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_shipment(client: TestClient, headers: dict[str, str], ref: str) -> str:
    res = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "reference_number": ref,
            "direction": "export",
            "exporter_name": "Apex Manufacturing",
            "importer_name": "Global Buyers GmbH",
            "origin_country": "IN",
            "destination_country": "DE",
            "operational_status": "in_transit",
            "gross_weight_kg": 1000,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_stage3_financial_intelligence_workflow_d_and_isolation(client: TestClient):
    h_a = _register(client, "Stage3 Org A", "s3_a@example.com")
    h_b = _register(client, "Stage3 Org B", "s3_b@example.com")
    ship_id = _create_shipment(client, h_a, "SHP-FIN-1001")

    # 1. Create & approve freight rate card (base=200 + 0.1/kg * 1000 = 300; +10% fuel=30; +20 toll => expected 350)
    rc = client.post(
        "/api/v1/freight/rate-cards",
        headers=h_a,
        json={
            "name": "Standard Sea-Road Corridor",
            "code": "RC-STD-01",
            "base_rate": 200,
            "rate_per_kg": 0.1,
            "fuel_surcharge_pct": 10,
            "toll_allowance": 20,
        },
    )
    assert rc.status_code == 201
    rc_id = rc.json()["id"]
    assert client.post(f"/api/v1/freight/rate-cards/{rc_id}/approve", headers=h_a).status_code == 200

    # 2. Submit overbilled freight invoice (billed 500 vs expected 350 => variance 150)
    inv1 = client.post(
        "/api/v1/freight/invoices",
        headers=h_a,
        json={
            "shipment_id": ship_id,
            "rate_card_id": rc_id,
            "invoice_number": "FINV-1001",
            "base_freight_amount": 400,
            "fuel_surcharge_amount": 60,
            "toll_amount": 40,
            "total_billed_amount": 500,
        },
    )
    assert inv1.status_code == 201
    i1 = inv1.json()
    assert i1["audit_status"] == "overbilled"
    assert i1["expected_amount"] == 350.0
    assert i1["variance_amount"] == 150.0

    # Duplicate invoice detection
    inv_dup = client.post(
        "/api/v1/freight/invoices",
        headers=h_a,
        json={
            "shipment_id": ship_id,
            "rate_card_id": rc_id,
            "invoice_number": "FINV-1001",
            "total_billed_amount": 500,
        },
    )
    assert inv_dup.status_code == 201
    assert inv_dup.json()["audit_status"] == "duplicate_suspect"
    assert inv_dup.json()["duplicate_of_invoice_id"] == i1["id"]

    # Duplicate cannot be approved blindly
    assert client.post(f"/api/v1/freight/invoices/{inv_dup.json()['id']}/approve", headers=h_a, json={}).status_code == 400

    # 3. Record expense & detect leakage (>15% over expected)
    exp = client.post(
        "/api/v1/freight/expenses",
        headers=h_a,
        json={
            "shipment_id": ship_id,
            "category": "detention",
            "description": "Port crane standby",
            "expected_amount": 50,
            "actual_amount": 180,
        },
    )
    assert exp.status_code == 201
    assert exp.json()["leakage_flag"] is True
    assert exp.json()["status"] == "flagged"

    # 4. Dashboard reflects live financial discrepancies & Copilot handles financial_query
    dash = client.get("/api/v1/dashboard/summary?range=30d", headers=h_a).json()
    assert dash["kpi"]["financial_discrepancies"]["value"] >= 2

    cop = client.post(
        "/api/v1/copilot/query",
        headers=h_a,
        json={"question": "Identify unusual freight charges and overbilling"},
    )
    assert cop.status_code == 200
    assert cop.json()["intent"] == "financial_query"
    assert "FINV-1001" in cop.json()["answer"]

    # 5. Approve corrected invoice i1, mark delivery & close shipment financially
    assert client.post(f"/api/v1/freight/invoices/{i1['id']}/approve", headers=h_a, json={}).status_code == 200
    upd_clos = client.put(
        f"/api/v1/shipments/{ship_id}/financial-closure",
        headers=h_a,
        json={
            "customer_invoice_number": "CINV-1001",
            "customer_billed_amount": 1200,
            "customer_paid_amount": 1200,
            "delivery_confirmed": True,
            "pod_received": True,
            "payment_settled": True,
        },
    )
    assert upd_clos.status_code == 200
    assert upd_clos.json()["net_margin_amount"] == 520.0  # 1200 - 500 - 180

    # Org B isolation
    assert client.get(f"/api/v1/shipments/{ship_id}/financial-closure", headers=h_b).status_code == 404


def test_stage4_risk_cargo_iot_workflows_and_agents(client: TestClient):
    h_a = _register(client, "Stage4 Org A", "s4_a@example.com")
    ship_id = _create_shipment(client, h_a, "SHP-IOT-2001")

    # Workflow F: Register cold-chain IoT sensor, simulate excursion, auto-create incident
    dev = client.post(
        "/api/v1/iot/devices",
        headers=h_a,
        json={
            "device_uid": "SIM-TEMP-01",
            "assigned_shipment_id": ship_id,
            "temp_min_c": 2.0,
            "temp_max_c": 8.0,
            "is_simulated_device": True,
        },
    )
    assert dev.status_code == 201
    dev_id = dev.json()["id"]

    sim_exc = client.post(
        f"/api/v1/iot/devices/{dev_id}/simulate",
        headers=h_a,
        json={"trigger_excursion": True},
    )
    assert sim_exc.status_code == 201
    assert sim_exc.json()["is_simulated"] is True
    assert sim_exc.json()["excursion_flag"] is True

    incidents = client.get(f"/api/v1/cargo/incidents?shipment_id={ship_id}", headers=h_a).json()
    assert len(incidents) == 1
    assert incidents[0]["incident_type"] == "temperature_excursion"

    # Risk overview surfaces explainable cargo/IoT risk factor + disclaimer
    risk = client.get("/api/v1/risk/overview", headers=h_a).json()
    assert "not a legal determination" in risk["disclaimer"].lower()
    assert risk["items"][0]["cargo_risk_score"] > 0

    # Workflow rule requires human approval before execution
    rule = client.post(
        "/api/v1/workflows/rules",
        headers=h_a,
        json={
            "name": "Escalate Cold Chain Alert",
            "trigger_event": "cold_chain.excursion",
            "action_type": "escalate_finding",
            "requires_human_approval": True,
        },
    )
    assert rule.status_code == 201
    trig = client.post(
        f"/api/v1/workflows/rules/{rule.json()['id']}/trigger",
        headers=h_a,
        json={"shipment_id": ship_id},
    )
    assert trig.status_code == 201
    assert trig.json()["status"] == "awaiting_approval"
    assert client.post(f"/api/v1/workflows/executions/{trig.json()['id']}/approve", headers=h_a).json()["status"] == "executed"

    # Controlled AI Agent run requires review
    agent = client.post(
        "/api/v1/agents/run",
        headers=h_a,
        json={"agent_type": "shipment_monitor", "shipment_id": ship_id},
    )
    assert agent.status_code == 201
    assert agent.json()["requires_approval"] is True
    assert "read_shipment" in agent.json()["tools_invoked_json"]


def test_stage5_ecosystem_twin_carbon_returns_and_webhooks(client: TestClient):
    h_a = _register(client, "Stage5 Org A", "s5_a@example.com")
    ship_id = _create_shipment(client, h_a, "SHP-TWIN-3001")

    # Workflow H: Collaborative Freight + Marketplace
    partner = client.post(
        "/api/v1/collaborative-freight/partners",
        headers=h_a,
        json={
            "partner_org_name": "EuroPort Logistics",
            "partner_type": "carrier",
            "contact_email": "ops@europort.example.com",
        },
    )
    assert partner.status_code == 201
    share = client.post(
        "/api/v1/collaborative-freight/shares",
        headers=h_a,
        json={"partner_id": partner.json()["id"], "shipment_id": ship_id},
    )
    assert share.status_code == 201

    lst = client.post(
        "/api/v1/marketplace/listings",
        headers=h_a,
        json={
            "shipment_id": ship_id,
            "title": "EU Port Drayage",
            "origin": "Rotterdam",
            "destination": "Frankfurt",
            "weight_kg": 2000,
        },
    )
    assert lst.status_code == 201
    qt = client.post(
        f"/api/v1/marketplace/listings/{lst.json()['id']}/quotes",
        headers=h_a,
        json={"transporter_name": "EuroPort Logistics", "quoted_amount": 650, "transit_days": 2},
    )
    assert qt.status_code == 201
    bk = client.post(f"/api/v1/marketplace/quotes/{qt.json()['id']}/book", headers=h_a)
    assert bk.status_code == 201
    assert bk.json()["status"] == "confirmed"

    # Workflow I: Carbon calculation with documented factors
    carb = client.post(
        "/api/v1/sustainability/carbon/calculate",
        headers=h_a,
        json={"shipment_id": ship_id, "distance_km": 1000, "weight_tonnes": 2.0, "transport_mode": "road"},
    )
    assert carb.status_code == 201
    assert carb.json()["estimated_co2e_kg"] == 124.0
    assert "GLEC" in carb.json()["emission_factor_source"]

    # Workflow G: Reverse Logistics RMA
    ret = client.post(
        "/api/v1/reverse-logistics/returns",
        headers=h_a,
        json={"original_shipment_id": ship_id, "rma_number": "RMA-3001", "reason": "damaged_cargo"},
    )
    assert ret.status_code == 201
    assert (
        client.patch(
            f"/api/v1/reverse-logistics/returns/{ret.json()['id']}",
            headers=h_a,
            json={"status": "closed", "condition_grade": "restockable"},
        ).json()["status"]
        == "closed"
    )

    # Digital Shipment Twin connects all layers
    twin = client.get(f"/api/v1/shipments/{ship_id}/twin", headers=h_a)
    assert twin.status_code == 200
    assert len(twin.json()["carbon_estimates"]) == 1
    assert len(twin.json()["returns"]) == 1

    # Enterprise Integration Connector: untested/missing credentials -> SANDBOX, never fake LIVE
    conn_sb = client.post(
        "/api/v1/integrations",
        headers=h_a,
        json={
            "provider_key": "erp_sandbox",
            "display_name": "Sandbox ERP Connector",
            "category": "erp",
            "is_configured": False,
            "sandbox_mode": True,
        },
    )
    assert conn_sb.status_code == 201
    assert client.post(f"/api/v1/integrations/{conn_sb.json()['id']}/test", headers=h_a).json()["connection_status"] == "SANDBOX"

    # Webhook connector with secret but no endpoint_url -> tests HMAC signatures cleanly
    conn = client.post(
        "/api/v1/integrations",
        headers=h_a,
        json={
            "provider_key": "erp_sap",
            "display_name": "SAP S/4HANA Connector",
            "category": "erp",
            "is_configured": True,
            "webhook_secret": "super-secret-hmac",
        },
    )
    assert conn.status_code == 201
    cid = conn.json()["id"]
    test_res = client.post(f"/api/v1/integrations/{cid}/test", headers=h_a)
    assert test_res.json()["connection_status"] == "MISSING_CREDENTIALS"

    # HMAC Webhook verification rejects invalid signature and deduplicates valid idempotent event
    raw_payload = b'{"event":"shipment.dispatched"}'
    assert (
        client.post(
            f"/api/v1/integrations/{cid}/webhook",
            headers={**h_a, "x-auditflow-signature": "bad-sig"},
            content=raw_payload,
        ).status_code
        == 401
    )
    secret_hash = hashlib.sha256(b"super-secret-hmac").hexdigest()
    good_sig = hmac.new(secret_hash.encode("utf-8"), raw_payload, hashlib.sha256).hexdigest()
    wh1 = client.post(
        f"/api/v1/integrations/{cid}/webhook",
        headers={**h_a, "x-auditflow-signature": good_sig, "x-idempotency-key": "idem-1"},
        content=raw_payload,
    )
    assert wh1.status_code == 200 and wh1.json()["processed"] is True
    wh2 = client.post(
        f"/api/v1/integrations/{cid}/webhook",
        headers={**h_a, "x-auditflow-signature": good_sig, "x-idempotency-key": "idem-1"},
        content=raw_payload,
    )
    assert wh2.status_code == 200 and wh2.json()["deduplicated"] is True

    # Stage 1 bulk actions + document retry endpoint check
    bulk = client.post(
        "/api/v1/shipments/bulk",
        headers=h_a,
        json={"shipment_ids": [ship_id], "action": "update_operational_status", "operational_status": "delivered"},
    )
    assert bulk.status_code == 200 and bulk.json()["updated_count"] == 1

