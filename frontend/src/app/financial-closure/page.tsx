"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, DollarSign, Lock, Wallet } from "lucide-react";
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

export default function FinancialClosurePage() {
  const qc = useQueryClient();
  const [selectedShipId, setSelectedShipId] = useState("");
  const [custInv, setCustInv] = useState("");
  const [custBilled, setCustBilled] = useState("1500");
  const [custPaid, setCustPaid] = useState("1500");
  const [transPaid, setTransPaid] = useState("0");
  const [podReceived, setPodReceived] = useState(true);
  const [paymentSettled, setPaymentSettled] = useState(true);
  const [msg, setMsg] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  const { data: overview } = useQuery({
    queryKey: ["financial-overview"],
    queryFn: () => apiFetch<any>("/financial/overview"),
  });
  const { data: rows = [] } = useQuery({
    queryKey: ["financial-closures"],
    queryFn: () => apiFetch<any[]>("/financial-closure"),
  });

  const updateMut = useMutation({
    mutationFn: () =>
      apiFetch(`/shipments/${selectedShipId}/financial-closure`, {
        method: "PUT",
        body: JSON.stringify({
          customer_invoice_number: custInv || undefined,
          customer_billed_amount: Number(custBilled),
          customer_paid_amount: Number(custPaid),
          transporter_paid_amount: Number(transPaid),
          pod_received: podReceived,
          customer_invoiced: Boolean(custInv || Number(custBilled) > 0),
          payment_settled: paymentSettled,
        }),
      }),
    onSuccess: () => {
      setMsg({ tone: "info", text: "Shipment AR/AP and closure milestones updated." });
      qc.invalidateQueries({ queryKey: ["financial-closures"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Failed to update closure." }),
  });

  const closeMut = useMutation({
    mutationFn: (shipmentId: string) =>
      apiFetch(`/shipments/${shipmentId}/financial-closure/close`, {
        method: "POST",
        body: JSON.stringify({ notes: "Approved for financial closure" }),
      }),
    onSuccess: () => {
      setMsg({ tone: "info", text: "Shipment financially closed with audit event recorded." });
      qc.invalidateQueries({ queryKey: ["financial-closures"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Cannot close shipment." }),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Shipment-to-Cash Closure"
          description="Track accounts receivable, transporter payables, delivery proof, freight reconciliation, shipment margin, and authorized closure."
        />

        {msg && <AlertBanner tone={msg.tone}>{msg.text}</AlertBanner>}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KPIStatCard
            title="AR Billed / Collected"
            value={`$${(overview?.total_ar_billed ?? 0).toLocaleString()}`}
            subtitle={`$${(overview?.total_ar_collected ?? 0).toLocaleString()} collected`}
            icon={<DollarSign className="w-5 h-5" />}
            tone="info"
          />
          <KPIStatCard
            title="AP Payable / Settled"
            value={`$${(overview?.total_ap_payable ?? 0).toLocaleString()}`}
            subtitle={`$${(overview?.total_ap_paid ?? 0).toLocaleString()} settled`}
            icon={<Wallet className="w-5 h-5" />}
            tone="warning"
          />
          <KPIStatCard
            title="Closed Shipments"
            value={overview?.closures_completed ?? 0}
            subtitle={`of ${rows.length} active shipments`}
            icon={<CheckCircle2 className="w-5 h-5" />}
            tone="success"
          />
          <KPIStatCard
            title="Open Discrepancies"
            value={overview?.financial_discrepancies_count ?? 0}
            icon={<Lock className="w-5 h-5" />}
            tone={(overview?.financial_discrepancies_count ?? 0) > 0 ? "danger" : "success"}
          />
        </div>

        <SurfaceCard className="space-y-3">
          <SectionTitle>Update Shipment AR / AP &amp; Settlement Milestones</SectionTitle>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <select
              value={selectedShipId}
              onChange={(e) => setSelectedShipId(e.target.value)}
              aria-label="Shipment for closure"
              className={SELECT_CLASSES}
            >
              <option value="">Select shipment...</option>
              {rows.map((r) => (
                <option key={r.shipment_id} value={r.shipment_id}>
                  {r.shipment_reference} · {r.customer_name}
                </option>
              ))}
            </select>
            <input
              value={custInv}
              onChange={(e) => setCustInv(e.target.value)}
              placeholder="Customer invoice # (e.g. CINV-2001)"
              className={INPUT_CLASSES}
            />
            <input
              value={custBilled}
              onChange={(e) => setCustBilled(e.target.value)}
              type="number"
              placeholder="Customer billed ($)"
              className={INPUT_CLASSES}
            />
            <input
              value={custPaid}
              onChange={(e) => setCustPaid(e.target.value)}
              type="number"
              placeholder="Customer paid ($)"
              className={INPUT_CLASSES}
            />
            <input
              value={transPaid}
              onChange={(e) => setTransPaid(e.target.value)}
              type="number"
              placeholder="Transporter paid ($)"
              className={INPUT_CLASSES}
            />
            <div className="flex items-center gap-4">
              <label className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={podReceived}
                  onChange={(e) => setPodReceived(e.target.checked)}
                />
                POD Received
              </label>
              <label className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={paymentSettled}
                  onChange={(e) => setPaymentSettled(e.target.checked)}
                />
                Settled
              </label>
            </div>
          </div>
          <Button
            size="sm"
            disabled={!selectedShipId || updateMut.isPending}
            onClick={() => updateMut.mutate()}
          >
            Save Financial Milestones
          </Button>
        </SurfaceCard>

        <SurfaceCard padded={false} className="overflow-hidden">
          <div className="px-5 py-3 border-b border-[var(--border)]">
            <SectionTitle>Shipment-to-Cash Pipeline ({rows.length})</SectionTitle>
          </div>
          {rows.length === 0 ? (
            <EmptyState title="No shipments in financial closure pipeline" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)] text-left border-b border-[var(--border)]">
                  <tr>
                    <th className="px-4 py-3">Shipment</th>
                    <th className="px-4 py-3">AR Billed</th>
                    <th className="px-4 py-3">AP Payable</th>
                    <th className="px-4 py-3">Expenses</th>
                    <th className="px-4 py-3">Net Margin</th>
                    <th className="px-4 py-3">Checkpoints</th>
                    <th className="px-4 py-3">Closure</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {rows.map((r: any) => (
                    <tr key={r.shipment_id}>
                      <td className="px-4 py-3 font-semibold">
                        <Link
                          href={`/shipments/${r.shipment_id}?tab=financials`}
                          className="text-[var(--accent-text)] hover:underline"
                        >
                          {r.shipment_reference}
                        </Link>
                      </td>
                      <td className="px-4 py-3 tabular-nums">
                        {r.currency} {r.customer_billed_amount}
                      </td>
                      <td className="px-4 py-3 tabular-nums">
                        {r.currency} {r.transporter_payable_amount}
                      </td>
                      <td className="px-4 py-3 tabular-nums">
                        {r.currency} {r.total_expenses_amount}
                      </td>
                      <td className="px-4 py-3 font-semibold tabular-nums">
                        {r.currency} {r.net_margin_amount}
                      </td>
                      <td className="px-4 py-3 text-[11px] text-[var(--text-secondary)]">
                        {r.delivery_confirmed ? "✓ Delivered" : "○ Delivery"} ·{" "}
                        {r.pod_received ? "✓ POD" : "○ POD"} ·{" "}
                        {r.freight_reconciled ? "✓ Freight" : "○ Freight"}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={r.closure_status} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        {r.closure_status !== "closed" && (
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={closeMut.isPending}
                            onClick={() => closeMut.mutate(r.shipment_id)}
                          >
                            Close Shipment
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SurfaceCard>
      </div>
    </AppShell>
  );
}
