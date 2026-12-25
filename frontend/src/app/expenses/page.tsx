"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Plus, Receipt } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { KPIStatCard } from "@/components/ui/KPIStatCard";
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

export default function ExpensesPage() {
  const qc = useQueryClient();
  const [shipmentId, setShipmentId] = useState("");
  const [category, setCategory] = useState("detention");
  const [description, setDescription] = useState("");
  const [expectedAmt, setExpectedAmt] = useState("0");
  const [actualAmt, setActualAmt] = useState("120");
  const [evidenceNote, setEvidenceNote] = useState("");
  const [leakageOnly, setLeakageOnly] = useState(false);
  const [msg, setMsg] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  const { data: overview } = useQuery({
    queryKey: ["financial-overview"],
    queryFn: () => apiFetch<any>("/financial/overview"),
  });
  const { data: expenses = [] } = useQuery({
    queryKey: ["freight-expenses", leakageOnly],
    queryFn: () => apiFetch<any[]>(`/freight/expenses?leakage_only=${leakageOnly}`),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-mini-expenses"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch("/freight/expenses", {
        method: "POST",
        body: JSON.stringify({
          shipment_id: shipmentId,
          category,
          description,
          expected_amount: Number(expectedAmt),
          actual_amount: Number(actualAmt),
          evidence_note: evidenceNote || undefined,
        }),
      }),
    onSuccess: () => {
      setDescription("");
      setEvidenceNote("");
      setMsg({ tone: "info", text: "Expense recorded and checked for leakage anomalies." });
      qc.invalidateQueries({ queryKey: ["freight-expenses"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Failed to record expense." }),
  });

  const decideMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "approved" | "disputed" | "rejected" }) =>
      apiFetch(`/freight/expenses/${id}/decision`, {
        method: "POST",
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["freight-expenses"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
  });

  const shipments = shipmentsData?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Expense Leakage Intelligence"
          description="Monitor fuel, tolls, detention, demurrage, loading/unloading, and waiting charges for duplicates and unexpected overruns."
        />

        {msg && <AlertBanner tone={msg.tone}>{msg.text}</AlertBanner>}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <KPIStatCard
            title="Flagged Leakage Items"
            value={overview?.flagged_expenses_count ?? 0}
            icon={<AlertTriangle className="w-5 h-5" />}
            tone={(overview?.flagged_expenses_count ?? 0) > 0 ? "danger" : "success"}
          />
          <KPIStatCard
            title="Leakage / Variance Total"
            value={`$${(overview?.expense_leakage_amount ?? 0).toLocaleString()}`}
            icon={<Receipt className="w-5 h-5" />}
            tone={(overview?.expense_leakage_amount ?? 0) > 0 ? "warning" : "success"}
          />
          <KPIStatCard
            title="Recorded Expenses"
            value={expenses.length}
            icon={<CheckCircle2 className="w-5 h-5" />}
            tone="info"
          />
        </div>

        <SurfaceCard className="space-y-3">
          <SectionTitle>Record Transport Expense</SectionTitle>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <select
              value={shipmentId}
              onChange={(e) => setShipmentId(e.target.value)}
              aria-label="Shipment"
              className={SELECT_CLASSES}
            >
              <option value="">Select shipment...</option>
              {shipments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.reference_number} · {s.customer_name || s.importer_name}
                </option>
              ))}
            </select>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              aria-label="Category"
              className={SELECT_CLASSES}
            >
              <option value="fuel">Fuel</option>
              <option value="toll">Toll</option>
              <option value="parking">Parking</option>
              <option value="detention">Detention</option>
              <option value="demurrage">Demurrage</option>
              <option value="loading_unloading">Loading / Unloading</option>
              <option value="waiting">Waiting</option>
              <option value="misc">Miscellaneous</option>
            </select>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Expense description"
              className={INPUT_CLASSES}
            />
            <input
              value={expectedAmt}
              onChange={(e) => setExpectedAmt(e.target.value)}
              type="number"
              placeholder="Expected amount ($)"
              className={INPUT_CLASSES}
            />
            <input
              value={actualAmt}
              onChange={(e) => setActualAmt(e.target.value)}
              type="number"
              placeholder="Actual amount ($)"
              className={INPUT_CLASSES}
            />
            <input
              value={evidenceNote}
              onChange={(e) => setEvidenceNote(e.target.value)}
              placeholder="Supporting evidence / receipt note"
              className={INPUT_CLASSES}
            />
          </div>
          <Button
            size="sm"
            disabled={!shipmentId || !description || createMut.isPending}
            onClick={() => createMut.mutate()}
          >
            <Plus className="w-3.5 h-3.5" />
            Record &amp; Scan Expense
          </Button>
        </SurfaceCard>

        <SurfaceCard>
          <SectionTitle
            right={
              <label className="inline-flex items-center gap-1.5 text-xs text-[var(--text-secondary)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={leakageOnly}
                  onChange={(e) => setLeakageOnly(e.target.checked)}
                />
                Flagged leakage only
              </label>
            }
          >
            Expense Ledger ({expenses.length})
          </SectionTitle>
          {expenses.length === 0 ? (
            <EmptyState title="No expenses recorded" />
          ) : (
            <div className="space-y-3">
              {expenses.map((e: any) => (
                <div
                  key={e.id}
                  className="p-3.5 rounded-xl border border-[var(--border)] flex flex-wrap items-center justify-between gap-3 text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 font-semibold text-[var(--text-primary)]">
                      <span className="uppercase">{e.category}</span> · {e.description} ·{" "}
                      <Link href={`/shipments/${e.shipment_id}`} className="text-[var(--accent-text)] hover:underline">
                        {e.shipment_reference}
                      </Link>
                      {e.leakage_flag && <StatusBadge status="high" label="Leakage Flag" />}
                    </div>
                    <div className="text-[var(--text-secondary)]">
                      Expected {e.currency} {e.expected_amount} vs Actual {e.currency} {e.actual_amount} (Variance{" "}
                      {e.variance_amount})
                    </div>
                    {e.leakage_reason && (
                      <div className="text-[var(--status-fail-text)]">{e.leakage_reason}</div>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={e.status} />
                    <Button size="sm" variant="secondary" onClick={() => decideMut.mutate({ id: e.id, status: "approved" })}>
                      Approve
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => decideMut.mutate({ id: e.id, status: "disputed" })}>
                      Dispute
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>
      </div>
    </AppShell>
  );
}
