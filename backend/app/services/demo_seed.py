from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.integrations.routing.service import plan_and_compare_routes
from app.models.fleet_routing import (
    DockSession,
    Driver,
    Facility,
    Geofence,
    LocationObservation,
    Route,
    RouteStop,
    SubcontractAssignment,
    TransportLeg,
    Vehicle,
    WaitingTimeRecord,
)
from app.models.operations import CustodyHandover, OperationalStatus, ShipmentEvent, Transporter
from app.models.shipment import Shipment, ShipmentStatus
from app.models.system import Notification
from app.services.audit import record_audit_event


def seed_demo_logistics_data(db: Session, org_id: str, user_id: str) -> dict:
    """Create clearly labeled DEMO-LOG-* shipments, transporters, events, and custody records."""
    existing = (
        db.query(Shipment)
        .filter(
            Shipment.organization_id == org_id,
            Shipment.reference_number.like("DEMO-LOG-%"),
        )
        .count()
    )
    if existing > 0:
        return {"seeded": False, "message": "Demo logistics dataset already loaded."}

    now = datetime.now(UTC)
    today = date.today()

    tr1 = Transporter(
        organization_id=org_id,
        name="Maersk Global Freight (Demo)",
        code="DEMO-MAERSK",
        mode_capabilities=["sea", "road"],
        contact_email="ops-demo@example.com",
        rating_score=4.6,
    )
    tr2 = Transporter(
        organization_id=org_id,
        name="BlueDart Air Cargo (Demo)",
        code="DEMO-BLUEDART",
        mode_capabilities=["air", "road"],
        contact_email="air-demo@example.com",
        rating_score=4.2,
    )
    db.add_all([tr1, tr2])
    db.flush()

    samples = [
        {
            "reference_number": "DEMO-LOG-1001",
            "direction": "import",
            "exporter_name": "HansTech GmbH",
            "importer_name": "Bharat Precision Imports Pvt Ltd",
            "customer_name": "Bharat Precision Imports (Demo)",
            "origin_country": "Germany",
            "destination_country": "India",
            "transport_mode": "sea",
            "status": ShipmentStatus.VERIFIED_FAILED.value,
            "operational_status": OperationalStatus.DELAYED.value,
            "expected_dispatch_date": today - timedelta(days=10),
            "expected_delivery_date": today - timedelta(days=1),
            "package_count": 48,
            "gross_weight_kg": Decimal("1050.00"),
            "net_weight_kg": Decimal("1000.00"),
            "transporter_id": tr1.id,
            "risk_score_cached": 65.0,
            "delay_hours_cached": 26.5,
            "product_summary": "CNC Industrial Bearings & Precision Valves (Demo Record)",
            "container_numbers": "MSCU1234567",
        },
        {
            "reference_number": "DEMO-LOG-1002",
            "direction": "export",
            "exporter_name": "Bharat Precision Imports Pvt Ltd",
            "importer_name": "EuroAuto Components AG",
            "customer_name": "EuroAuto Components (Demo)",
            "origin_country": "India",
            "destination_country": "Germany",
            "transport_mode": "air",
            "status": ShipmentStatus.VERIFIED_PASSED.value,
            "operational_status": OperationalStatus.IN_TRANSIT.value,
            "expected_dispatch_date": today - timedelta(days=2),
            "expected_delivery_date": today + timedelta(days=2),
            "package_count": 18,
            "gross_weight_kg": Decimal("420.00"),
            "net_weight_kg": Decimal("395.00"),
            "transporter_id": tr2.id,
            "risk_score_cached": 12.0,
            "delay_hours_cached": 0.0,
            "product_summary": "Forged Alloy Steering Assemblies (Demo Record)",
            "container_numbers": "AWB-176-991042",
        },
        {
            "reference_number": "DEMO-LOG-1003",
            "direction": "import",
            "exporter_name": "Nippon Robotics KK",
            "importer_name": "Deccan Automation Ltd",
            "customer_name": "Deccan Automation (Demo)",
            "origin_country": "Japan",
            "destination_country": "India",
            "transport_mode": "sea",
            "status": ShipmentStatus.APPROVED_INTERNAL.value,
            "operational_status": OperationalStatus.DELIVERED.value,
            "expected_dispatch_date": today - timedelta(days=14),
            "expected_delivery_date": today - timedelta(days=3),
            "actual_delivery_date": today - timedelta(days=3),
            "package_count": 24,
            "gross_weight_kg": Decimal("2100.00"),
            "net_weight_kg": Decimal("1980.00"),
            "transporter_id": tr1.id,
            "risk_score_cached": 8.0,
            "delay_hours_cached": 0.0,
            "product_summary": "Servo Actuators & PLC Controllers (Demo Record)",
            "container_numbers": "MAEU8841209",
        },
        {
            "reference_number": "DEMO-LOG-1004",
            "direction": "export",
            "exporter_name": "Apex Pharma Exports",
            "importer_name": "Nordic MedSupply AB",
            "customer_name": "Nordic MedSupply (Demo)",
            "origin_country": "India",
            "destination_country": "Sweden",
            "transport_mode": "air",
            "status": ShipmentStatus.PENDING_REVIEW.value,
            "operational_status": OperationalStatus.AT_WAREHOUSE.value,
            "expected_dispatch_date": today - timedelta(days=4),
            "expected_delivery_date": today + timedelta(days=1),
            "package_count": 12,
            "gross_weight_kg": Decimal("190.00"),
            "net_weight_kg": Decimal("175.00"),
            "transporter_id": tr2.id,
            "risk_score_cached": 42.0,
            "delay_hours_cached": 4.0,
            "product_summary": "Cold-Chain Diagnostic Reagents (Demo Record)",
            "container_numbers": "AWB-125-441908",
        },
    ]

    created_ids: list[str] = []
    for idx, sdata in enumerate(samples):
        sh = Shipment(
            organization_id=org_id,
            created_by_id=user_id,
            assigned_operator_id=user_id,
            shipment_date=sdata["expected_dispatch_date"],
            currency="USD",
            notes="Sample demonstration shipment record (clearly marked as demo data).",
            **sdata,
        )
        db.add(sh)
        db.flush()
        created_ids.append(sh.id)

        db.add(
            ShipmentEvent(
                organization_id=org_id,
                shipment_id=sh.id,
                event_type="shipment_created",
                operational_status="booked",
                title=f"Shipment {sh.reference_number} booked (Demo)",
                location_name=sh.origin_country,
                occurred_at=now - timedelta(days=5 + idx),
                source_type="demo_seed",
                actor_user_id=user_id,
            )
        )
        db.add(
            ShipmentEvent(
                organization_id=org_id,
                shipment_id=sh.id,
                event_type="status_update",
                operational_status=sh.operational_status,
                title=f"Status updated to {sh.operational_status.replace('_', ' ')}",
                location_name=sh.destination_country if sh.operational_status == "delivered" else sh.origin_country,
                occurred_at=now - timedelta(hours=6 + idx * 4),
                source_type="demo_seed",
                actor_user_id=user_id,
            )
        )

    # Add custody handovers for first two shipments (one clean, one with gap/qty mismatch)
    db.add(
        CustodyHandover(
            organization_id=org_id,
            shipment_id=created_ids[0],
            sequence_no=1,
            sender_name="HansTech Warehouse Hamburg",
            sender_role="shipper",
            receiver_name="Maersk Global Freight (Demo)",
            receiver_role="carrier",
            location_name="Hamburg Port Terminal 3",
            handed_over_at=now - timedelta(days=4),
            condition_status="shortage",
            quantity_expected=Decimal("1000"),
            quantity_received=Decimal("950"),
            unit="units",
            acknowledgment_type="signature",
            acknowledged_by="J. Mueller",
            discrepancy_flag=True,
            discrepancy_notes="50 units short at port gate-in (Demo).",
            verification_status="discrepancy",
            created_by_id=user_id,
        )
    )
    db.add(
        CustodyHandover(
            organization_id=org_id,
            shipment_id=created_ids[1],
            sequence_no=1,
            sender_name="Pune Export Hub",
            sender_role="warehouse",
            receiver_name="BlueDart Air Cargo (Demo)",
            receiver_role="carrier",
            location_name="Mumbai Air Cargo Complex",
            handed_over_at=now - timedelta(days=1),
            condition_status="sealed",
            quantity_expected=Decimal("500"),
            quantity_received=Decimal("500"),
            unit="units",
            acknowledgment_type="digital_ack",
            acknowledged_by="R. Kulkarni",
            discrepancy_flag=False,
            verification_status="verified",
            created_by_id=user_id,
        )
    )

    db.add(
        Notification(
            organization_id=org_id,
            user_id=user_id,
            title="Demo logistics dataset loaded",
            message="4 sample DEMO-LOG-* shipments, 2 transporters, and custody handovers are ready for exploration.",
            link="/dashboard",
            is_read=False,
        )
    )
    record_audit_event(
        db,
        action="demo.dataset_seeded",
        entity_type="organization",
        entity_id=org_id,
        organization_id=org_id,
        user_id=user_id,
        after_state={"shipments_created": len(created_ids)},
    )

    # Stage 2 Demo Fleet, Facilities, Geofences, Routes, Subcontract, Dock Sessions & Simulated GPS
    veh1 = Vehicle(
        organization_id=org_id,
        transporter_id=tr1.id,
        registration_no="MH-04-AF-9012",
        vehicle_type="container_trailer",
        capacity_kg=24000.0,
        capacity_cbm=68.0,
    )
    veh2 = Vehicle(
        organization_id=org_id,
        transporter_id=tr2.id,
        registration_no="KA-01-AF-4421",
        vehicle_type="truck",
        capacity_kg=12000.0,
        capacity_cbm=40.0,
    )
    db.add_all([veh1, veh2])
    db.flush()

    drv1 = Driver(
        organization_id=org_id,
        transporter_id=tr1.id,
        full_name="Rajesh Patil (Demo)",
        license_no="MH04-2021-8891",
        phone="+91-98000-11122",
    )
    drv2 = Driver(
        organization_id=org_id,
        transporter_id=tr2.id,
        full_name="Suresh Nair (Demo)",
        license_no="KA01-2020-3321",
        phone="+91-98000-33344",
    )
    db.add_all([drv1, drv2])
    db.flush()

    fac1 = Facility(
        organization_id=org_id,
        name="Mumbai JNPT Port Warehouse (Demo)",
        code="DEMO-JNPT",
        facility_type="port",
        country_code="IN",
        lat=18.95,
        lng=72.95,
        geofence_radius_m=1500.0,
    )
    fac2 = Facility(
        organization_id=org_id,
        name="Pune Chakan Fulfillment Hub (Demo)",
        code="DEMO-PUNE",
        facility_type="warehouse",
        country_code="IN",
        lat=18.76,
        lng=73.86,
        geofence_radius_m=800.0,
    )
    db.add_all([fac1, fac2])
    db.flush()

    db.add_all(
        [
            Geofence(
                organization_id=org_id,
                facility_id=fac1.id,
                name="JNPT Port Zone",
                center_lat=18.95,
                center_lng=72.95,
                radius_meters=1500.0,
            ),
            Geofence(
                organization_id=org_id,
                facility_id=fac2.id,
                name="Pune Hub Gate",
                center_lat=18.76,
                center_lng=73.86,
                radius_meters=800.0,
            ),
        ]
    )

    # Plan routes & simulated observations for demo shipments
    demo_routes = [
        (created_ids[0], "Hamburg", "Mumbai", "sea", 53.5511, 9.9937, 18.95, 72.95, (29.8, 41.2), True),
        (created_ids[1], "Pune", "Frankfurt", "air", 18.5204, 73.8567, 50.1109, 8.6821, (36.5, 42.1), False),
        (created_ids[2], "Tokyo", "Mumbai", "sea", 35.6762, 139.6503, 18.95, 72.95, (18.95, 72.95), False),
        (created_ids[3], "Mumbai", "Stockholm", "air", 19.076, 72.8777, 59.3293, 18.0686, (19.08, 72.88), False),
    ]
    for idx, (sid, orig, dest, mode, olat, olng, dlat, dlng, ping, deviate) in enumerate(demo_routes):
        opts = plan_and_compare_routes(
            origin_name=orig,
            destination_name=dest,
            origin_coords=(olat, olng),
            destination_coords=(dlat, dlng),
            transport_mode=mode,
        )
        best = opts[0]
        rt = Route(
            organization_id=org_id,
            shipment_id=sid,
            name=best.name,
            origin_json={"name": orig, "lat": olat, "lng": olng},
            destination_json={"name": dest, "lat": dlat, "lng": dlng},
            total_distance_km=best.distance_km,
            estimated_duration_min=best.duration_min,
            estimated_cost=best.estimated_cost,
            polyline_json=best.polyline,
            optimization_strategy=best.strategy,
            provider_used="demo_simulated",
            assumptions_json=best.assumptions,
        )
        db.add(rt)
        db.flush()
        db.add(
            RouteStop(
                organization_id=org_id,
                route_id=rt.id,
                sequence_no=1,
                stop_type="pickup",
                location_name=orig,
                lat=olat,
                lng=olng,
                status="departed",
            )
        )
        db.add(
            TransportLeg(
                organization_id=org_id,
                shipment_id=sid,
                sequence_no=1,
                mode=mode,
                transporter_id=tr1.id if idx % 2 == 0 else tr2.id,
                vehicle_id=veh1.id if idx % 2 == 0 else veh2.id,
                driver_id=drv1.id if idx % 2 == 0 else drv2.id,
                origin_name=orig,
                destination_name=dest,
                planned_departure=now - timedelta(days=3),
                actual_departure=now - timedelta(days=3),
                planned_eta=now + timedelta(days=2),
                predicted_eta=now + timedelta(days=3 if deviate else 2),
                distance_km=best.distance_km,
                status="delayed" if deviate else ("completed" if idx == 2 else "in_transit"),
            )
        )
        db.add(
            LocationObservation(
                organization_id=org_id,
                shipment_id=sid,
                vehicle_id=veh1.id if idx % 2 == 0 else veh2.id,
                lat=ping[0],
                lng=ping[1],
                speed_kmh=0.0 if idx == 2 else 46.5,
                location_name=f"Simulated Position ({orig} → {dest})",
                source_type="demo_simulated",
                is_simulated=True,
                observed_at=now - timedelta(minutes=18 + idx * 15),
                deviation_km=142.0 if deviate else 1.2,
                deviation_flag=deviate,
            )
        )

    db.add(
        SubcontractAssignment(
            organization_id=org_id,
            shipment_id=created_ids[0],
            primary_transporter_id=tr1.id,
            subcontracted_transporter_id=tr2.id,
            vehicle_id=veh2.id,
            driver_id=drv2.id,
            approval_status="pending",
            unauthorized_flag=True,
            notes="Last-mile handover reassigned without pre-approval (Demo).",
        )
    )

    ds = DockSession(
        organization_id=org_id,
        facility_id=fac1.id,
        shipment_id=created_ids[0],
        dock_code="DOCK-B4",
        arrival_at=now - timedelta(hours=5),
        gate_in_at=now - timedelta(hours=4, minutes=20),
        dock_assigned_at=now - timedelta(hours=3),
        loading_start_at=now - timedelta(hours=2, minutes=30),
        waiting_minutes=120.0,
        delay_cause="Port customs inspection queue",
        status="docked",
    )
    db.add(ds)
    db.flush()
    db.add(
        WaitingTimeRecord(
            organization_id=org_id,
            dock_session_id=ds.id,
            stage="gate_wait",
            duration_minutes=80.0,
            sla_threshold_minutes=45.0,
            breached_sla=True,
        )
    )
    db.commit()
    return {"seeded": True, "shipments_created": len(created_ids)}

