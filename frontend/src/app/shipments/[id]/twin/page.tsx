"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { ActivityTimeline } from "@/components/ui/ActivityTimeline";
import { RiskBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { PageHeader, SectionTitle, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function DigitalShipmentTwinPage() {
  const { id } = useParams<{ id: string }>();
  const { data: twin, isLoading } = useQuery({
    queryKey: ["shipment-twin", id],
    queryFn: () => apiFetch<any>(`/shipments/${id}/twin`),
  });

  const s = twin?.shipment;

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title={s ? `Digital Shipment Twin · ${s.reference_number}` : "Digital Shipment Twin"}
          description="Unified immutable lifecycle representation connecting documents, transport, GPS, warehouse, custody, cargo condition, IoT telemetry, findings, risk, carbon, and financial closure."
          breadcrumbs={[
            { label: "Shipments", href: "/shipments" },
            { label: s?.reference_number || "Shipment", href: `/shipments/${id}` },
            { label: "Digital Twin" },
          ]}
          actions={
            <Link
              href={`/shipments/${id}`}
              className="px-3.5 py-2 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-medium text-[var(--text-primary)]"
            >
              Back to Workspace
            </Link>
          }
        />

        {isLoading || !twin ? (
          <div className="text-sm text-[var(--text-muted)]">Loading Digital Twin state...</div>
        ) : (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
              <SurfaceCard>
                <div className="text-[var(--text-muted)]">Documents</div>
                <div className="text-lg font-semibold mt-0.5">{twin.documents?.length ?? 0}</div>
              </SurfaceCard>
              <SurfaceCard>
                <div className="text-[var(--text-muted)]">Findings</div>
                <div className="text-lg font-semibold mt-0.5">{twin.findings?.length ?? 0}</div>
              </SurfaceCard>
              <SurfaceCard>
                <div className="text-[var(--text-muted)]">Custody Steps</div>
                <div className="text-lg font-semibold mt-0.5">{twin.custody_handovers?.length ?? 0}</div>
              </SurfaceCard>
              <SurfaceCard>
                <div className="text-[var(--text-muted)]">GPS Observations</div>
                <div className="text-lg font-semibold mt-0.5">{twin.locations?.length ?? 0}</div>
              </SurfaceCard>
              <SurfaceCard>
                <div className="text-[var(--text-muted)]">IoT Readings</div>
                <div className="text-lg font-semibold mt-0.5">{twin.telemetry?.length ?? 0}</div>
              </SurfaceCard>
              <SurfaceCard>
                <div className="text-[var(--text-muted)]">Risk Score</div>
                <div className="mt-1">
                  <RiskBadge score={twin.latest_risk?.overall_risk_score ?? s.risk_score_cached} />
                </div>
              </SurfaceCard>
            </div>

            <div className="grid lg:grid-cols-2 gap-6 text-xs">
              <SurfaceCard className="space-y-2">
                <SectionTitle>Financial Closure &amp; Carbon State</SectionTitle>
                <div>
                  Closure Status:{" "}
                  <StatusBadge status={twin.financial_closure?.closure_status || "open"} /> · Margin:{" "}
                  {twin.financial_closure?.currency || s.currency}{" "}
                  {twin.financial_closure?.net_margin_amount ?? 0}
                </div>
                <div>
                  Carbon Estimates: {twin.carbon_estimates?.length ?? 0} · Cargo Incidents:{" "}
                  {twin.cargo_incidents?.length ?? 0} · Returns: {twin.returns?.length ?? 0}
                </div>
              </SurfaceCard>

              <SurfaceCard className="space-y-2">
                <SectionTitle>Chronological Twin Timeline ({twin.events?.length ?? 0})</SectionTitle>
                <ActivityTimeline events={twin.events || []} />
              </SurfaceCard>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}

