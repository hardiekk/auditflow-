"use client";

import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Clock, Timer, Warehouse } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { KPIStatCard } from "@/components/ui/KPIStatCard";
import { EmptyState, PageHeader, SectionTitle, SurfaceCard } from "@/components/ui/Primitives";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch } from "@/lib/api";

export default function DelaysIntelligencePage() {
  const { data, isLoading } = useQuery({
    queryKey: ["delay-analytics"],
    queryFn: () => apiFetch<any>("/delays/analytics"),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Dock-to-Delivery Delay Intelligence"
          description="Analyze gate-in, dock assignment, loading dwell times, SLA breaches, and recurring delay root causes."
        />

        {isLoading || !data ? (
          <div className="text-sm text-[var(--text-muted)]">Loading delay analytics...</div>
        ) : (
          <>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <KPIStatCard
                title="Dock Sessions"
                value={data.total_dock_sessions}
                icon={<Warehouse className="w-5 h-5" />}
                tone="info"
              />
              <KPIStatCard
                title="Avg Waiting Time"
                value={`${data.avg_waiting_minutes} min`}
                icon={<Timer className="w-5 h-5" />}
                tone={data.avg_waiting_minutes > 45 ? "warning" : "success"}
              />
              <KPIStatCard
                title="SLA Breaches"
                value={data.sla_breaches}
                icon={<AlertTriangle className="w-5 h-5" />}
                tone={data.sla_breaches > 0 ? "danger" : "success"}
              />
              <KPIStatCard
                title="Delayed Shipments"
                value={data.delayed_shipments_count}
                icon={<Clock className="w-5 h-5" />}
                tone={data.delayed_shipments_count > 0 ? "danger" : "info"}
              />
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <SurfaceCard>
                <SectionTitle>Delay Causes Breakdown</SectionTitle>
                {data.delay_causes.length === 0 ? (
                  <EmptyState title="No delay causes recorded yet" />
                ) : (
                  <div className="space-y-2.5 text-xs">
                    {data.delay_causes.map((c: any) => (
                      <div
                        key={c.cause}
                        className="p-3 rounded-lg border border-[var(--border)] flex justify-between"
                      >
                        <span className="font-medium text-[var(--text-primary)]">{c.cause}</span>
                        <StatusBadge status={`${c.count} incident(s)`} tone="review" showIcon={false} />
                      </div>
                    ))}
                  </div>
                )}
              </SurfaceCard>

              <SurfaceCard>
                <SectionTitle>Stage SLA Waiting Metrics</SectionTitle>
                {data.stage_breakdown.length === 0 ? (
                  <EmptyState title="No stage waiting-time records yet" />
                ) : (
                  <div className="space-y-2.5 text-xs">
                    {data.stage_breakdown.map((st: any) => (
                      <div
                        key={st.stage}
                        className="p-3 rounded-lg border border-[var(--border)] flex justify-between items-center"
                      >
                        <div>
                          <div className="font-semibold uppercase text-[var(--text-primary)]">
                            {st.stage.replace(/_/g, " ")}
                          </div>
                          <div className="text-[var(--text-muted)]">
                            Average {st.avg_minutes} min
                          </div>
                        </div>
                        <StatusBadge
                          status={st.breaches > 0 ? `${st.breaches} breaches` : "Within SLA"}
                          tone={st.breaches > 0 ? "fail" : "pass"}
                        />
                      </div>
                    ))}
                  </div>
                )}
              </SurfaceCard>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}

