"use client";

import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, PageHeader, SectionTitle, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function SystemHealthPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["system-status"],
    queryFn: () => apiFetch<any>("/system/status"),
    refetchInterval: 10_000,
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="System Health & Processing Jobs"
          description="Monitor OCR/extraction worker status, AI provider availability, and recent job timings."
        />

        {isLoading || !data ? (
          <div className="text-sm text-[var(--text-muted)]">Checking system status...</div>
        ) : (
          <>
            <div className="grid sm:grid-cols-4 gap-4">
              <SurfaceCard className="p-4">
                <div className="text-xs text-[var(--text-muted)]">Environment</div>
                <div className="text-lg font-semibold text-[var(--text-primary)] mt-1">
                  {data.environment}
                </div>
              </SurfaceCard>
              <SurfaceCard className="p-4">
                <div className="text-xs text-[var(--text-muted)]">AI Provider</div>
                <div className="text-lg font-semibold text-[var(--text-primary)] mt-1">
                  {data.ai_provider}
                </div>
              </SurfaceCard>
              <SurfaceCard className="p-4">
                <div className="text-xs text-[var(--text-muted)]">AI Capability Mode</div>
                <div className="text-sm font-semibold text-[var(--text-primary)] mt-1.5">
                  {data.ai_degraded
                    ? "Degraded (Local Deterministic)"
                    : `Active (${data.ai_model || data.ai_provider})`}
                </div>
              </SurfaceCard>
              <SurfaceCard className="p-4">
                <div className="text-xs text-[var(--text-muted)]">Queue Backend</div>
                <div className="text-lg font-semibold text-[var(--text-primary)] mt-1">
                  {data.redis_configured ? "Redis Worker" : "In-Process Worker"}
                </div>
              </SurfaceCard>
            </div>

            <SurfaceCard>
              <SectionTitle>Recent AI Provider Runs</SectionTitle>
              {!data.recent_ai_runs || data.recent_ai_runs.length === 0 ? (
                <EmptyState title="No AI provider runs recorded yet" />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-[var(--border)] text-left text-[var(--text-muted)]">
                        <th className="py-2 pr-4">Provider</th>
                        <th className="py-2 pr-4">Model</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4">Latency</th>
                        <th className="py-2 pr-4">Valid JSON</th>
                        <th className="py-2">Note</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {data.recent_ai_runs.map((r: any) => (
                        <tr key={r.id}>
                          <td className="py-2.5 pr-4 font-semibold uppercase text-[var(--text-primary)]">
                            {r.provider}
                          </td>
                          <td className="py-2.5 pr-4 font-mono text-[var(--text-secondary)]">
                            {r.model_name}
                          </td>
                          <td className="py-2.5 pr-4">
                            <StatusBadge status={r.status === "success" ? "PASS" : "REVIEW"} label={r.status} />
                          </td>
                          <td className="py-2.5 pr-4 text-[var(--text-secondary)]">
                            {r.latency_ms ?? 0} ms
                          </td>
                          <td className="py-2.5 pr-4 text-[var(--text-secondary)]">
                            {r.output_valid ? "Yes" : "No"}
                          </td>
                          <td className="py-2.5 text-[var(--text-muted)]">
                            {r.error_message || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </SurfaceCard>

            <SurfaceCard>
              <SectionTitle>Recent Document Extraction Jobs</SectionTitle>
              {data.recent_jobs.length === 0 ? (
                <EmptyState title="No extraction jobs recorded yet" />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-[var(--border)] text-left text-[var(--text-muted)]">
                        <th className="py-2 pr-4">Job ID</th>
                        <th className="py-2 pr-4">Version ID</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4">Attempts</th>
                        <th className="py-2 pr-4">Duration</th>
                        <th className="py-2">Error</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {data.recent_jobs.map((j: any) => (
                        <tr key={j.id}>
                          <td className="py-2.5 pr-4 font-mono text-[var(--text-primary)]">
                            {j.id.slice(0, 8)}
                          </td>
                          <td className="py-2.5 pr-4 font-mono text-[var(--text-secondary)]">
                            {j.document_version_id.slice(0, 8)}
                          </td>
                          <td className="py-2.5 pr-4">
                            <StatusBadge status={j.status} />
                          </td>
                          <td className="py-2.5 pr-4 text-[var(--text-secondary)]">
                            {j.attempts}
                          </td>
                          <td className="py-2.5 pr-4 text-[var(--text-secondary)]">
                            {j.processing_ms ?? "—"} ms
                          </td>
                          <td className="py-2.5 text-[var(--status-fail-text)]">
                            {j.error_message || "—"}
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
