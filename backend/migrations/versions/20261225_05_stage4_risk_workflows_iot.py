"""stage4_risk_workflows_iot

Revision ID: 20261225_05
Revises: 20261225_04
Create Date: 2026-12-25 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261225_05"
down_revision: str | None = "20261225_04"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "risk_assessments",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("overall_risk_score", sa.Float(), nullable=False),
        sa.Column("risk_band", sa.String(length=20), nullable=False),
        sa.Column("delay_risk_score", sa.Float(), nullable=False),
        sa.Column("discrepancy_risk_score", sa.Float(), nullable=False),
        sa.Column("financial_risk_score", sa.Float(), nullable=False),
        sa.Column("cargo_risk_score", sa.Float(), nullable=False),
        sa.Column("certificate_risk_score", sa.Float(), nullable=False),
        sa.Column("transporter_risk_score", sa.Float(), nullable=False),
        sa.Column("factors_json", sa.JSON(), nullable=False),
        sa.Column("disclaimer", sa.String(length=300), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_risk_assessments_organization_id", "risk_assessments", ["organization_id"])
    op.create_index("ix_risk_assessments_shipment_id", "risk_assessments", ["shipment_id"])
    op.create_index("ix_risk_org_ship", "risk_assessments", ["organization_id", "shipment_id"])

    op.create_table(
        "workflow_rules",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("trigger_event", sa.String(length=80), nullable=False),
        sa.Column("condition_json", sa.JSON(), nullable=False),
        sa.Column("action_type", sa.String(length=60), nullable=False),
        sa.Column("requires_human_approval", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("created_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_rules_organization_id", "workflow_rules", ["organization_id"])
    op.create_index("ix_wf_rules_org_active", "workflow_rules", ["organization_id", "is_active"])

    op.create_table(
        "workflow_executions",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("workflow_rule_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("trigger_event", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("proposed_action_json", sa.JSON(), nullable=False),
        sa.Column("approved_by_id", sa.String(length=36), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_rule_id"], ["workflow_rules.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_executions_organization_id", "workflow_executions", ["organization_id"])
    op.create_index("ix_wf_exec_org_status", "workflow_executions", ["organization_id", "status"])

    op.create_table(
        "ai_agent_runs",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("agent_type", sa.String(length=60), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("recommendations_json", sa.JSON(), nullable=False),
        sa.Column("tools_invoked_json", sa.JSON(), nullable=False),
        sa.Column("token_usage_json", sa.JSON(), nullable=True),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("approved_by_id", sa.String(length=36), nullable=True),
        sa.Column("initiated_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["initiated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_agent_runs_organization_id", "ai_agent_runs", ["organization_id"])
    op.create_index("ix_agent_runs_org_created", "ai_agent_runs", ["organization_id", "created_at"])

    op.create_table(
        "cargo_inspections",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("inspector_name", sa.String(length=160), nullable=False),
        sa.Column("inspection_stage", sa.String(length=50), nullable=False),
        sa.Column("seal_number", sa.String(length=100), nullable=True),
        sa.Column("seal_intact", sa.Boolean(), nullable=False),
        sa.Column("packaging_condition", sa.String(length=40), nullable=False),
        sa.Column("quantity_expected", sa.Float(), nullable=True),
        sa.Column("quantity_observed", sa.Float(), nullable=True),
        sa.Column("shortage_qty", sa.Float(), nullable=False),
        sa.Column("damage_detected", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("inspected_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["inspected_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cargo_inspections_organization_id", "cargo_inspections", ["organization_id"])
    op.create_index("ix_cargo_insp_org_ship", "cargo_inspections", ["organization_id", "shipment_id"])

    op.create_table(
        "cargo_incidents",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("inspection_id", sa.String(length=36), nullable=True),
        sa.Column("incident_type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("responsible_party", sa.String(length=180), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("corrective_action", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("resolved_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["inspection_id"], ["cargo_inspections.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cargo_incidents_organization_id", "cargo_incidents", ["organization_id"])
    op.create_index("ix_cargo_inc_org_status", "cargo_incidents", ["organization_id", "status"])

    op.create_table(
        "iot_devices",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("device_uid", sa.String(length=100), nullable=False),
        sa.Column("device_type", sa.String(length=50), nullable=False),
        sa.Column("assigned_shipment_id", sa.String(length=36), nullable=True),
        sa.Column("temp_min_c", sa.Float(), nullable=False),
        sa.Column("temp_max_c", sa.Float(), nullable=False),
        sa.Column("humidity_max_pct", sa.Float(), nullable=False),
        sa.Column("is_simulated_device", sa.Boolean(), nullable=False),
        sa.Column("battery_pct", sa.Float(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "device_uid", name="uq_org_iot_uid"),
    )
    op.create_index("ix_iot_devices_organization_id", "iot_devices", ["organization_id"])
    op.create_index("ix_iot_devices_assigned_shipment_id", "iot_devices", ["assigned_shipment_id"])

    op.create_table(
        "telemetry_records",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=True),
        sa.Column("humidity_pct", sa.Float(), nullable=True),
        sa.Column("shock_g", sa.Float(), nullable=True),
        sa.Column("door_open", sa.Boolean(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("excursion_flag", sa.Boolean(), nullable=False),
        sa.Column("excursion_reason", sa.Text(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["device_id"], ["iot_devices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_telemetry_records_organization_id", "telemetry_records", ["organization_id"])
    op.create_index("ix_telemetry_records_device_id", "telemetry_records", ["device_id"])
    op.create_index("ix_telem_ship_time", "telemetry_records", ["shipment_id", "recorded_at"])


def downgrade() -> None:
    op.drop_index("ix_telem_ship_time", table_name="telemetry_records")
    op.drop_index("ix_telemetry_records_device_id", table_name="telemetry_records")
    op.drop_index("ix_telemetry_records_organization_id", table_name="telemetry_records")
    op.drop_table("telemetry_records")

    op.drop_index("ix_iot_devices_assigned_shipment_id", table_name="iot_devices")
    op.drop_index("ix_iot_devices_organization_id", table_name="iot_devices")
    op.drop_table("iot_devices")

    op.drop_index("ix_cargo_inc_org_status", table_name="cargo_incidents")
    op.drop_index("ix_cargo_incidents_organization_id", table_name="cargo_incidents")
    op.drop_table("cargo_incidents")

    op.drop_index("ix_cargo_insp_org_ship", table_name="cargo_inspections")
    op.drop_index("ix_cargo_inspections_organization_id", table_name="cargo_inspections")
    op.drop_table("cargo_inspections")

    op.drop_index("ix_agent_runs_org_created", table_name="ai_agent_runs")
    op.drop_index("ix_ai_agent_runs_organization_id", table_name="ai_agent_runs")
    op.drop_table("ai_agent_runs")

    op.drop_index("ix_wf_exec_org_status", table_name="workflow_executions")
    op.drop_index("ix_workflow_executions_organization_id", "workflow_executions")
    op.drop_table("workflow_executions")

    op.drop_index("ix_wf_rules_org_active", table_name="workflow_rules")
    op.drop_index("ix_workflow_rules_organization_id", table_name="workflow_rules")
    op.drop_table("workflow_rules")

    op.drop_index("ix_risk_org_ship", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_shipment_id", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_organization_id", table_name="risk_assessments")
    op.drop_table("risk_assessments")

