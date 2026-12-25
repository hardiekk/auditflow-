import hashlib
import hmac
import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.core.config import Settings, validate_production_readiness
from app.core.database import Base
from app.integrations.routing import service as routing_service
from app.workers import worker


def _register(client: TestClient, org_name: str, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": org_name,
            "country_code": "IN",
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Infra Admin",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_google_maps_and_fallback_routing_adapters(monkeypatch):
    # Without Google Maps key -> falls back cleanly to local_haversine_fallback in test env (never fakes Google Maps)
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    options_fallback = routing_service.plan_and_compare_routes(
        origin_name="Mumbai",
        destination_name="Pune",
        transport_mode="road",
    )
    assert len(options_fallback) == 3
    assert options_fallback[0].provider_used == "local_haversine_fallback"
    assert options_fallback[0].assumptions["traffic_aware"] is False

    # With mocked Google Maps Routes v2 & Geocoding response -> uses google_maps_routes_v2
    monkeypatch.setattr(
        routing_service,
        "compute_google_route",
        lambda pts, avoid_tolls=False: {
            "distance_km": 148.5,
            "duration_min": 165.0,
            "static_duration_min": 150.0,
            "traffic_delay_min": 15.0,
            "polyline": pts,
            "provider_used": "google_maps_routes_v2",
            "traffic_aware": True,
        },
    )
    options_google = routing_service.plan_and_compare_routes(
        origin_name="Mumbai",
        destination_name="Pune",
        transport_mode="road",
    )
    assert options_google[0].provider_used == "google_maps_routes_v2"
    assert options_google[0].assumptions["traffic_aware"] is True
    assert options_google[0].distance_km == 148.5


def test_telematics_webhook_hmac_timestamp_validation_and_dedup(client: TestClient):
    h_a = _register(client, "Telematics Org", "telematics_prod@example.com")
    sh = client.post(
        "/api/v1/shipments",
        headers=h_a,
        json={
            "reference_number": "SHP-GPS-5001",
            "direction": "export",
            "exporter_name": "Hub A",
            "importer_name": "Hub B",
            "origin_country": "IN",
            "destination_country": "DE",
        },
    ).json()

    conn = client.post(
        "/api/v1/integrations",
        headers=h_a,
        json={
            "provider_key": "gps_telematics",
            "display_name": "Fleet GPS Feed",
            "category": "telematics",
            "webhook_secret": "gps-hmac-secret-999",
            "sandbox_mode": False,
            "is_configured": True,
        },
    ).json()
    cid = conn["id"]
    assert conn["credential_hint"] == "••••-999"
    # Secret must never be leaked back on list
    listed = client.get("/api/v1/integrations", headers=h_a).json()
    assert "gps-hmac-secret-999" not in str(listed)

    # Register GPS/IoT device
    dev = client.post(
        "/api/v1/iot/devices",
        headers=h_a,
        json={
            "device_uid": "GPS-UNIT-77",
            "device_type": "gps_tracker",
            "assigned_shipment_id": sh["id"],
            "is_simulated_device": False,
        },
    )
    assert dev.status_code == 201

    # Future timestamp (>5m ahead) rejected with 422
    future_iso = (datetime.now(UTC) + timedelta(minutes=30)).isoformat()
    bad_ts = client.post(
        "/api/v1/telematics/webhook",
        headers=h_a,
        json={
            "device_uid": "GPS-UNIT-77",
            "lat": 19.076,
            "lng": 72.8777,
            "observed_at": future_iso,
            "idempotency_key": "ping-bad-ts",
        },
    )
    assert bad_ts.status_code == 422

    # Valid signed webhook accepted & deduplicated on repeat
    raw_body = (
        f'{{"device_uid":"GPS-UNIT-77","lat":19.076,"lng":72.8777,"idempotency_key":"ping-ok-1","connector_id":"{cid}"}}'
    ).encode()
    assert (
        client.post(
            "/api/v1/telematics/webhook",
            headers={**h_a, "Content-Type": "application/json", "x-auditflow-signature": "wrong"},
            content=raw_body,
        ).status_code
        == 401
    )

    secret_hash = hashlib.sha256(b"gps-hmac-secret-999").hexdigest()
    good_sig = hmac.new(secret_hash.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    ok1 = client.post(
        "/api/v1/telematics/webhook",
        headers={**h_a, "Content-Type": "application/json", "x-auditflow-signature": good_sig},
        content=raw_body,
    )
    assert ok1.status_code == 201
    assert ok1.json()["deduplicated"] is False

    ok2 = client.post(
        "/api/v1/telematics/webhook",
        headers={**h_a, "Content-Type": "application/json", "x-auditflow-signature": good_sig},
        content=raw_body,
    )
    assert ok2.status_code == 201
    assert ok2.json()["deduplicated"] is True


def test_builtin_provider_probes_report_missing_credentials_and_fallback(
    client: TestClient, monkeypatch
):
    from app.core.config import get_settings

    h_a = _register(client, "Builtin Probe Org", "probe_prod@example.com")
    # 1. With real settings (if OPENROUTER_API_KEY is present in .env, probe reports LIVE; else MISSING_CREDENTIALS)
    r_or_live = client.post("/api/v1/integrations/test-builtin/openrouter", headers=h_a)
    assert r_or_live.status_code == 200
    assert r_or_live.json()["connection_status"] in {"LIVE", "MISSING_CREDENTIALS"}

    # 2. Explicitly simulate missing credentials -> must report MISSING_CREDENTIALS
    settings = get_settings()
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "")
    r_or = client.post("/api/v1/integrations/test-builtin/openrouter", headers=h_a)
    assert r_or.status_code == 200
    assert r_or.json()["connection_status"] == "MISSING_CREDENTIALS"

    r_gm = client.post("/api/v1/integrations/test-builtin/google_maps", headers=h_a)
    assert r_gm.status_code == 200
    assert r_gm.json()["connection_status"] == "MISSING_CREDENTIALS"

    r_osrm = client.post("/api/v1/integrations/test-builtin/osrm", headers=h_a)
    assert r_osrm.status_code == 200
    assert r_osrm.json()["connection_status"] == "FALLBACK"


def test_postgresql_ddl_compatibility_and_production_env_validation():
    # Every SQLAlchemy table must compile cleanly to PostgreSQL DDL
    pg_dialect = postgresql.dialect()
    compiled_tables = []
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {table.name}" in ddl
        compiled_tables.append(table.name)
    assert "shipments" in compiled_tables
    assert "integration_connectors" in compiled_tables
    assert "freight_invoices" in compiled_tables

    # Production readiness validator flags unsafe dev settings
    unsafe_prod = Settings(
        APP_ENV="production",
        DATABASE_URL="sqlite:///./auditflow_local.db",
        REDIS_URL="",
        CORS_ORIGINS="*",
    )
    res = validate_production_readiness(unsafe_prod)
    assert res["ready"] is False
    assert len(res["blockers"]) >= 3


def test_redis_worker_crash_recovery_dlq_and_backup_restore(tmp_path: Path):
    # Minimal fake Redis implementing list ops needed by worker.py
    class FakeRedis:
        def __init__(self):
            self.lists: dict[str, list[bytes]] = {}
            self.kv: dict[str, int] = {}

        def ping(self):
            return True

        def lpush(self, key: str, val):
            raw = val.encode() if isinstance(val, str) else val
            self.lists.setdefault(key, []).insert(0, raw)

        def rpoplpush(self, src: str, dst: str):
            arr = self.lists.get(src, [])
            if not arr:
                return None
            item = arr.pop()
            self.lists.setdefault(dst, []).insert(0, item)
            return item

        def llen(self, key: str) -> int:
            return len(self.lists.get(key, []))

        def delete(self, key: str):
            self.kv.pop(key, None)

    fake = FakeRedis()
    fake.lpush(worker.PROCESSING_KEY, "ver-interrupted-1")
    fake.lpush(worker.DEAD_LETTER_KEY, "ver-dlq-1")

    stats_before = worker.get_worker_queue_stats(client=fake)
    assert stats_before["processing"] == 1
    assert stats_before["dead_letter"] == 1

    worker._requeue_inflight_jobs(fake)
    moved = worker.requeue_dead_letter_jobs(client=fake)
    assert moved == 1
    stats_after = worker.get_worker_queue_stats(client=fake)
    assert stats_after["processing"] == 0
    assert stats_after["dead_letter"] == 0
    assert stats_after["queued"] == 2

    # Verify SQLite backup & restore parity tool
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "backup_restore_verify.py"
    spec = importlib.util.spec_from_file_location("backup_restore_verify", script_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    import sqlite3

    db_file = tmp_path / "sample.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE t1 (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute("INSERT INTO t1 VALUES (1, 'row1'), (2, 'row2')")
    conn.commit()
    conn.close()

    res = mod.verify_sqlite_backup_and_restore(db_file, tmp_path / "backups")
    assert res["tables_verified"] == 1
    assert res["total_rows"] == 2
    assert len(res["sha256"]) == 64
