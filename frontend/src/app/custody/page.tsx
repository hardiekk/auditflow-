"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Link2, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { KPIStatCard } from "@/components/ui/KPIStatCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, PageHeader, SectionTitle, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function CustodyPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["custody-overview"],
    queryFn: () => apiFetch<any>("/custody/overview"),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Chain-of-Custody Intelligence"
          description="Monitor every custody handover, proof of receipt, quantity check, and custody-chain break across active shipments."
        />

        {isLoading || !data ? (
          <div className="text-sm text-[var(--text-muted)]">Loading custody records...</div>
        ) : (
          <>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <KPIStatCard
                title="Total Handovers"
                value={data.total_handovers}
                icon={<Link2 className="w-5 h-5" />}
                tone="info"
              />
              <KPIStatCard
                title="Verified Handovers"
                value={data.verified_count}
                icon={<CheckCircle2 className="w-5 h-5" />}
                tone="success"
              />
              <KPIStatCard
                title="Pending Proof"
                value={data.pending_proof_count}
                icon={<AlertTriangle className="w-5 h-5" />}
                tone="warning"
              />
              <KPIStatCard
                title="Detected Anomalies"
                value={data.anomaly_count}
                icon={<ShieldAlert className="w-5 h-5" />}
                tone={data.anomaly_count > 0 ? "danger" : "success"}
              />
            </div>

            {data.anomalies.length > 0 && (
              <SurfaceCard>
                <SectionTitle>Detected Custody Anomalies ({data.anomalies.length})</SectionTitle>
                <div className="space-y-2.5">
                  {data.anomalies.map((a: any, idx: number) => (
                    <div
                      key={`${a.shipment_id}-${idx}`}
                      className="p-3.5 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)]/60 flex flex-wrap items-center justify-between gap-3 text-xs"
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <StatusBadge status={a.severity} />
                          <span className="font-semibold text-[var(--text-primary)]">
                            {a.reference_number} · {a.type.replace(/_/g, " ")}
                          </span>
                        </div>
                        <p className="text-[var(--text-secondary)]">{a.description}</p>
                      </div>
                      <Link
                        href={`/shipments/${a.shipment_id}?tab=custody`}
                        className="font-medium text-[var(--accent-text)] hover:underline"
                      >
                        Inspect Custody →
                      </Link>
                    </div>
                  ))}
                </div>
              </SurfaceCard>
            )}

            <SurfaceCard padded={false} className="overflow-hidden">
              <div className="p-4 border-b border-[var(--border)]">
                <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                  Custody Handover Ledger
                </h2>
              </div>
              {data.handovers.length === 0 ? (
                <EmptyState
                  title="No custody handovers recorded yet"
                  description="Open any shipment and use the Chain of Custody tab to record sender-to-receiver handovers."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead className="bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)] text-left border-b border-[var(--border)]">
                      <tr>
                        <th className="px-4 py-3">Shipment</th>
                        <th className="px-4 py-3">#</th>
                        <th className="px-4 py-3">Sender → Receiver</th>
                        <th className="px-4 py-3">Location</th>
                        <th className="px-4 py-3">Condition</th>
                        <th className="px-4 py-3">Qty Check</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {data.handovers.map((h: any) => (
                        <tr key={h.id}>
                          <td className="px-4 py-3 font-medium">
                            <Link
                              href={`/shipments/${h.shipment_id}?tab=custody`}
                              className="text-[var(--accent-text)] hover:underline"
                            >
                              {h.shipment_reference}
                            </Link>
                          </td>
                          <td className="px-4 py-3">#{h.sequence_no}</td>
                          <td className="px-4 py-3 text-[var(--text-primary)]">
                            {h.sender_name} → {h.receiver_name}
                          </td>
                          <td className="px-4 py-3 text-[var(--text-secondary)]">
                            {h.location_name}
                          </td>
                          <td className="px-4 py-3">
                            <StatusBadge status={h.condition_status} />
                          </td>
                          <td className="px-4 py-3 font-mono">
                            {h.quantity_expected ?? "—"} / {h.quantity_received ?? "—"}{" "}
                            {h.unit || ""}
                          </td>
                          <td className="px-4 py-3">
                            <StatusBadge status={h.verification_status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </SurfaceCard>
          </>
        )}
      </div>
    </AppShell>
  );
}

