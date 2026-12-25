"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CheckCircle2, Play, Plus, Workflow } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { AlertBanner, StatusBadge } from "@/components/ui/StatusBadge";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function WorkflowsAndAgentsPage() {
  const qc = useQueryClient();
  const [banner, setBanner] = useState<{ tone: "info" | "fail"; text: string } | null>(null);
  const [ruleName, setRuleName] = useState("");
  const [triggerEvent, setTriggerEvent] = useState("shipment.delayed");
  const [actionType, setActionType] = useState("notify_operator");
  const [reqApproval, setReqApproval] = useState(true);
  const [triggerShipId, setTriggerShipId] = useState("");

  const [agentType, setAgentType] = useState("shipment_monitor");
  const [agentShipId, setAgentShipId] = useState("");

  const { data: wfData } = useQuery({
    queryKey: ["workflow-rules"],
    queryFn: () => apiFetch<{ rules: any[]; executions: any[] }>("/workflows/rules"),
  });
  const { data: agentRuns = [] } = useQuery({
    queryKey: ["agent-runs"],
    queryFn: () => apiFetch<any[]>("/agents/runs"),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-mini-wf"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const createRuleMut = useMutation({
    mutationFn: () =>
      apiFetch("/workflows/rules", {
        method: "POST",
        body: JSON.stringify({
          name: ruleName,
          trigger_event: triggerEvent,
          action_type: actionType,
          requires_human_approval: reqApproval,
        }),
      }),
    onSuccess: () => {
      setRuleName("");
      setBanner({ tone: "info", text: "Workflow rule created." });
      qc.invalidateQueries({ queryKey: ["workflow-rules"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Failed to create rule." }),
  });

  const triggerMut = useMutation({
    mutationFn: (ruleId: string) =>
      apiFetch(`/workflows/rules/${ruleId}/trigger`, {
        method: "POST",
        body: JSON.stringify({ shipment_id: triggerShipId || null }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["workflow-rules"] });
      setBanner({ tone: "info", text: "Workflow rule triggered." });
    },
  });

  const approveExecMut = useMutation({
    mutationFn: (execId: string) =>
      apiFetch(`/workflows/executions/${execId}/approve`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["workflow-rules"] }),
  });

  const runAgentMut = useMutation({
    mutationFn: () =>
      apiFetch("/agents/run", {
        method: "POST",
        body: JSON.stringify({
          agent_type: agentType,
          shipment_id: agentShipId || null,
        }),
      }),
    onSuccess: () => {
      setBanner({ tone: "info", text: "AI agent analysis completed and queued for human review." });
      qc.invalidateQueries({ queryKey: ["agent-runs"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Agent execution failed." }),
  });

  const approveAgentMut = useMutation({
    mutationFn: (runId: string) => apiFetch(`/agents/runs/${runId}/approve`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agent-runs"] }),
  });

  const rules = wfData?.rules ?? [];
  const executions = wfData?.executions ?? [];
  const shipments = shipmentsData?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Workflows & Controlled AI Agents"
          description="Configure permission-aware operational workflows and invoke read-only specialist AI agents with mandatory human approval for consequential actions."
        />

        {banner && <AlertBanner tone={banner.tone}>{banner.text}</AlertBanner>}

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle>
              <span className="inline-flex items-center gap-2">
                <Workflow className="w-4 h-4 text-[var(--brand-primary)]" />
                Create Automated Workflow Rule
              </span>
            </SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <input
                value={ruleName}
                onChange={(e) => setRuleName(e.target.value)}
                placeholder="Rule name (e.g. Escalate Overbilled Freight)"
                className={`${INPUT_CLASSES} sm:col-span-2`}
              />
              <select
                value={triggerEvent}
                onChange={(e) => setTriggerEvent(e.target.value)}
                aria-label="Trigger event"
                className={SELECT_CLASSES}
              >
                <option value="shipment.delayed">Trigger: Shipment Delayed</option>
                <option value="finding.critical">Trigger: Quantity Mismatch / Critical Finding</option>
                <option value="freight.overbilled">Trigger: Freight Overbilling</option>
                <option value="certificate.expiring">Trigger: Certificate Expiring</option>
                <option value="delivery.confirmed">Trigger: Delivery Confirmed</option>
              </select>
              <select
                value={actionType}
                onChange={(e) => setActionType(e.target.value)}
                aria-label="Action type"
                className={SELECT_CLASSES}
              >
                <option value="notify_operator">Action: Notify Operator</option>
                <option value="escalate_finding">Action: Escalate Compliance Finding</option>
                <option value="open_financial_dispute">Action: Open Financial Dispute</option>
                <option value="start_closure_checklist">Action: Start Financial Closure</option>
              </select>
              <label className="inline-flex items-center gap-2 sm:col-span-2">
                <input
                  type="checkbox"
                  checked={reqApproval}
                  onChange={(e) => setReqApproval(e.target.checked)}
                />
                Require human approval before execution (recommended)
              </label>
            </div>
            <Button
              size="sm"
              disabled={!ruleName || createRuleMut.isPending}
              onClick={() => createRuleMut.mutate()}
            >
              <Plus className="w-3.5 h-3.5" />
              Save Workflow Rule
            </Button>
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>
              <span className="inline-flex items-center gap-2">
                <Bot className="w-4 h-4 text-[var(--brand-primary)]" />
                Run Controlled AI Agent
              </span>
            </SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <select
                value={agentType}
                onChange={(e) => setAgentType(e.target.value)}
                aria-label="Select AI agent"
                className={SELECT_CLASSES}
              >
                <option value="shipment_monitor">Shipment Monitor Agent</option>
                <option value="delay_investigator">Delay Investigator Agent</option>
                <option value="freight_auditor">Freight Invoice Auditor Agent</option>
                <option value="finding_prioritizer">Finding Prioritizer Agent</option>
                <option value="executive_summarizer">Executive Summary Agent</option>
              </select>
              <select
                value={agentShipId}
                onChange={(e) => setAgentShipId(e.target.value)}
                aria-label="Target shipment"
                className={SELECT_CLASSES}
              >
                <option value="">Organization-wide scope</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.reference_number}
                  </option>
                ))}
              </select>
            </div>
            <Button size="sm" disabled={runAgentMut.isPending} onClick={() => runAgentMut.mutate()}>
              <Play className="w-3.5 h-3.5" />
              {runAgentMut.isPending ? "Running Agent..." : "Execute Agent Scan"}
            </Button>
          </SurfaceCard>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle
              right={
                <select
                  value={triggerShipId}
                  onChange={(e) => setTriggerShipId(e.target.value)}
                  aria-label="Test shipment"
                  className={SELECT_CLASSES}
                >
                  <option value="">Any / global</option>
                  {shipments.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.reference_number}
                    </option>
                  ))}
                </select>
              }
            >
              Workflow Rules ({rules.length}) &amp; Executions ({executions.length})
            </SectionTitle>
            {rules.length === 0 ? (
              <EmptyState title="No workflow rules configured" />
            ) : (
              <div className="space-y-2 text-xs">
                {rules.map((r: any) => (
                  <div key={r.id} className="p-3 rounded-lg border border-[var(--border)] flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-[var(--text-primary)]">{r.name}</div>
                      <div className="text-[var(--text-secondary)]">
                        {r.trigger_event} → {r.action_type} · {r.requires_human_approval ? "Human Approval" : "Auto-Notify"}
                      </div>
                    </div>
                    <Button size="sm" variant="secondary" onClick={() => triggerMut.mutate(r.id)}>
                      Trigger
                    </Button>
                  </div>
                ))}
              </div>
            )}
            {executions.length > 0 && (
              <div className="pt-2 border-t border-[var(--border)] space-y-2 text-xs">
                {executions.slice(0, 6).map((ex: any) => (
                  <div key={ex.id} className="p-2.5 rounded-lg bg-[var(--bg-surface-secondary)] flex items-center justify-between gap-2">
                    <span>
                      {ex.trigger_event} → {ex.proposed_action_json?.action_type}
                    </span>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={ex.status} />
                      {ex.status === "awaiting_approval" && (
                        <Button size="sm" variant="secondary" onClick={() => approveExecMut.mutate(ex.id)}>
                          Approve
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>AI Agent Execution Log ({agentRuns.length})</SectionTitle>
            {agentRuns.length === 0 ? (
              <EmptyState title="No AI agent runs recorded yet" />
            ) : (
              <div className="space-y-3 text-xs max-h-96 overflow-y-auto">
                {agentRuns.map((run: any) => (
                  <div key={run.id} className="p-3.5 rounded-xl border border-[var(--border)] space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--text-primary)] uppercase">
                        {run.agent_type.replace(/_/g, " ")}
                      </span>
                      <div className="flex items-center gap-2">
                        <StatusBadge status={run.status} />
                        {run.status === "awaiting_approval" && (
                          <Button size="sm" variant="secondary" onClick={() => approveAgentMut.mutate(run.id)}>
                            <CheckCircle2 className="w-3 h-3" />
                            Approve Plan
                          </Button>
                        )}
                      </div>
                    </div>
                    <p className="text-[var(--text-secondary)] whitespace-pre-wrap leading-relaxed">
                      {run.summary_text}
                    </p>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      Tools: {(run.tools_invoked_json || []).join(", ")}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>
        </div>
      </div>
    </AppShell>
  );
}

