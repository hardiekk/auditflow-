"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { KPIStatCard } from "@/components/ui/KPIStatCard";
import { AlertBanner, RiskBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { Button, EmptyState, PageHeader, SectionTitle, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function RiskIntelligencePage() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["risk-overview"],
    queryFn: () => apiFetch<any>("/risk/overview"),
  });

  const recalcMut = useMutation({
    mutationFn: (shipmentId: string) =>
      apiFetch(`/shipments/${shipmentId}/risk/recalculate`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["risk-overview"] }),
  });

  const items = data?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Risk Intelligence"
          description="Explainable, multi-factor operational review-priority scoring across delivery delays, verification discrepancies, financial leakage, cargo condition, certificates, and carrier compliance."
        />

        <AlertBanner tone="info">
          <strong>Review Indicator Policy:</strong>{" "}
          {data?.disclaimer ||
            "Internal operational review-priority indicators only; not legal determinations or proof of fraud."}
        </AlertBanner>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <KPIStatCard
            title="High / Critical Priority"
            value={data?.high_or_critical_count ?? 0}
            icon={<ShieldAlert className="w-5 h-5" />}
            tone={(data?.high_or_critical_count ?? 0) > 0 ? "danger" : "success"}
          />
          <KPIStatCard
            title="Medium Priority"
            value={data?.medium_count ?? 0}
            icon={<AlertTriangle className="w-5 h-5" />}
            tone="warning"
          />
          <KPIStatCard
            title="Low Priority"
            value={data?.low_count ?? 0}
            icon={<ShieldCheck className="w-5 h-5" />}
            tone="success"
          />
        </div>

        <SurfaceCard>
          <SectionTitle>Shipment Risk Breakdown ({items.length})</SectionTitle>
          {isLoading ? (
            <div className="text-xs text-[var(--text-muted)]">Computing explainable risk factors...</div>
          ) : items.length === 0 ? (
            <EmptyState title="No active shipments to assess" />
          ) : (
            <div className="space-y-3">
              {items.map((item: any) => (
                <div
                  key={item.shipment_id}
                  className="p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/50 space-y-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <Link
                        href={`/shipments/${item.shipment_id}`}
                        className="text-sm font-semibold text-[var(--accent-text)] hover:underline"
                      >
                        {item.shipment_reference}
                      </Link>
                      <span className="text-[var(--text-secondary)]">{item.customer}</span>
                      <StatusBadge status={item.operational_status} />
                    </div>
                    <div className="flex items-center gap-2">
                      <RiskBadge score={item.overall_risk_score} />
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={recalcMut.isPending}
                        onClick={() => recalcMut.mutate(item.shipment_id)}
                      >
                        <RefreshCw className="w-3 h-3" />
                        Recalculate
                      </Button>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-6 gap-2 text-[11px] text-[var(--text-secondary)]">
                    <div>Delay: {item.delay_risk_score}</div>
                    <div>Docs/R1-R10: {item.discrepancy_risk_score}</div>
                    <div>Financial: {item.financial_risk_score}</div>
                    <div>Cargo/IoT: {item.cargo_risk_score}</div>
                    <div>Certificates: {item.certificate_risk_score}</div>
                    <div>Carrier: {item.transporter_risk_score}</div>
                  </div>
                  {item.factors?.length > 0 && (
                    <div className="space-y-1 pt-1 border-t border-[var(--border)]">
                      {item.factors.map((f: any, idx: number) => (
                        <div key={idx} className="text-[11px] text-[var(--text-primary)]">
                          • <span className="uppercase font-semibold">{f.category}:</span> {f.evidence}{" "}
                          <span className="text-[var(--text-muted)]">({f.recommended_action})</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>
      </div>
    </AppShell>
  );
}
