"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

function FindingsWorkspaceInner() {
  const qc = useQueryClient();
  const searchParams = useSearchParams();
  const [statusFilter, setStatusFilter] = useState(searchParams.get("status") || "");
  const [severityFilter, setSeverityFilter] = useState(searchParams.get("severity") || "");
  const [ruleFilter, setRuleFilter] = useState(searchParams.get("rule_code") || "");
  const [shipmentFilter] = useState(searchParams.get("shipment_id") || "");
  const [reason, setReason] = useState("Reviewed supporting evidence");

  const { data, isLoading } = useQuery({
    queryKey: ["findings", statusFilter, severityFilter, ruleFilter, shipmentFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (severityFilter) params.set("severity", severityFilter);
      if (ruleFilter) params.set("rule_code", ruleFilter);
      if (shipmentFilter) params.set("shipment_id", shipmentFilter);
      return apiFetch<{ items: any[]; total: number }>(`/findings?${params.toString()}`);
    },
  });

  const reviewMut = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: string }) =>
      apiFetch(`/findings/${id}/review`, {
        method: "POST",
        body: JSON.stringify({ decision, reason }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["findings"] }),
  });

  const items = data?.items || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Findings & Exceptions Workspace"
        description="Inspect evidence-backed discrepancies side by side with source documents and record auditable review decisions."
        actions={
          <div className="flex flex-wrap gap-2">
            <select
              id="finding-status-filter"
              aria-label="Filter findings by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className={SELECT_CLASSES}
            >
              <option value="">All statuses</option>
              <option value="open">Open</option>
              <option value="in_review">Under Review</option>
              <option value="resolved">Resolved</option>
              <option value="accepted_risk">Accepted Risk</option>
              <option value="reopened">Reopened</option>
            </select>

            <select
              id="finding-severity-filter"
              aria-label="Filter findings by severity"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className={SELECT_CLASSES}
            >
              <option value="">All severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <select
              id="finding-rule-filter"
              aria-label="Filter findings by rule"
              value={ruleFilter}
              onChange={(e) => setRuleFilter(e.target.value)}
              className={SELECT_CLASSES}
            >
              <option value="">All rules (R1–R10)</option>
              {["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10"].map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
        }
      />

      <div className="flex flex-wrap items-center gap-3">
        <label
          htmlFor="default-review-reason"
          className="text-xs font-medium text-[var(--text-secondary)]"
        >
          Audit Resolution Reason:
        </label>
        <input
          id="default-review-reason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          className={`${INPUT_CLASSES} max-w-md`}
        />
      </div>

      {isLoading ? (
        <div className="text-sm text-[var(--text-muted)]">Loading findings...</div>
      ) : items.length === 0 ? (
        <SurfaceCard>
          <EmptyState
            title="No discrepancy findings match the current filter"
            description="Try clearing filters or run verification on a shipment."
          />
        </SurfaceCard>
      ) : (
        <div className="space-y-4">
          {items.map((f) => (
            <SurfaceCard key={f.id} className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <StatusBadge
                    status={f.severity}
                    label={`${f.rule_code} · ${f.severity.toUpperCase()}`}
                  />
                  <span className="font-semibold text-sm text-[var(--text-primary)]">
                    {f.title}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <Link
                    href={`/shipments/${f.shipment_id}/compare`}
                    className="text-xs font-medium text-[var(--accent-text)] hover:underline"
                  >
                    Compare Source Docs
                  </Link>
                  <Link
                    href={`/shipments/${f.shipment_id}`}
                    className="text-xs font-medium text-[var(--text-secondary)] hover:underline"
                  >
                    View Shipment
                  </Link>
                  <StatusBadge status={f.status} />
                </div>
              </div>

              <div className="grid lg:grid-cols-2 gap-4">
                <div className="space-y-3">
                  <p className="text-sm text-[var(--text-secondary)]">{f.explanation}</p>
                  <div className="grid sm:grid-cols-3 gap-2.5 text-xs bg-[var(--bg-surface-secondary)] border border-[var(--border)] p-3 rounded-lg">
                    <div>
                      <span className="text-[var(--text-muted)]">Expected: </span>
                      <span className="font-medium text-[var(--text-primary)]">
                        {f.expected_value || "—"}
                      </span>
                    </div>
                    <div>
                      <span className="text-[var(--text-muted)]">Observed: </span>
                      <span className="font-medium text-[var(--text-primary)]">
                        {f.observed_value || "—"}
                      </span>
                    </div>
                    <div>
                      <span className="text-[var(--text-muted)]">Difference: </span>
                      <span className="font-mono text-[var(--text-primary)]">
                        {f.absolute_difference || "—"} ({f.relative_difference || "—"})
                      </span>
                    </div>
                  </div>
                  <div className="text-xs text-[var(--accent-text)]">
                    Recommended Action: {f.suggested_action}
                  </div>
                </div>

                {/* Side-by-Side Source Evidence Panel */}
                <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/60 space-y-2">
                  <div className="text-xs font-semibold text-[var(--text-primary)]">
                    Supporting Document Evidence ({f.evidence?.length || 0})
                  </div>
                  {!f.evidence || f.evidence.length === 0 ? (
                    <div className="text-xs text-[var(--text-muted)]">
                      No document-level evidence attached.
                    </div>
                  ) : (
                    <div className="space-y-2 max-h-40 overflow-y-auto">
                      {f.evidence.map((ev: any) => (
                        <div
                          key={ev.id}
                          className="p-2.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border)] text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium capitalize text-[var(--text-primary)] inline-flex items-center gap-1">
                              <FileText className="w-3.5 h-3.5 text-[var(--brand-primary)]" />
                              {(ev.document_type || "document").replace(/_/g, " ")} · p.
                              {ev.page_number || 1}
                            </span>
                            {ev.document_id && (
                              <Link
                                href={`/documents/${ev.document_id}`}
                                className="text-[var(--accent-text)] hover:underline"
                              >
                                Open Doc
                              </Link>
                            )}
                          </div>
                          <div className="text-[var(--text-secondary)]">
                            {ev.field_name}:{" "}
                            <span className="font-mono font-medium">
                              {ev.normalized_value || ev.raw_value || "—"}
                            </span>
                          </div>
                          {ev.supporting_text && (
                            <div className="text-[11px] text-[var(--text-muted)] truncate">
                              {ev.supporting_text}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <Button
                  variant="success"
                  size="sm"
                  onClick={() => reviewMut.mutate({ id: f.id, decision: "resolved" })}
                >
                  Mark Resolved
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => reviewMut.mutate({ id: f.id, decision: "in_review" })}
                >
                  Under Review
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => reviewMut.mutate({ id: f.id, decision: "accepted_risk" })}
                >
                  Accept Risk
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => reviewMut.mutate({ id: f.id, decision: "reopened" })}
                >
                  Reopen
                </Button>
              </div>
            </SurfaceCard>
          ))}
        </div>
      )}
    </div>
  );
}

export default function FindingsPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="text-sm text-[var(--text-muted)]">Loading findings...</div>}>
        <FindingsWorkspaceInner />
      </Suspense>
    </AppShell>
  );
}
