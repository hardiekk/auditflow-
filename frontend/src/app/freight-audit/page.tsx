"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileSpreadsheet, Plus, ShieldAlert } from "lucide-react";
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

export default function FreightAuditPage() {
  const qc = useQueryClient();
  const [banner, setBanner] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  // Rate card state
  const [rcName, setRcName] = useState("");
  const [rcCode, setRcCode] = useState("");
  const [rcBase, setRcBase] = useState("250");
  const [rcPerKm, setRcPerKm] = useState("1.5");
  const [rcPerKg, setRcPerKg] = useState("0.2");
  const [rcFuelPct, setRcFuelPct] = useState("10");
  const [rcToll, setRcToll] = useState("45");

  // Freight invoice state
  const [invShipId, setInvShipId] = useState("");
  const [invRcId, setInvRcId] = useState("");
  const [invNum, setInvNum] = useState("");
  const [invBase, setInvBase] = useState("300");
  const [invFuel, setInvFuel] = useState("50");
  const [invToll, setInvToll] = useState("45");
  const [invTotal, setInvTotal] = useState("395");

  const { data: overview } = useQuery({
    queryKey: ["financial-overview"],
    queryFn: () => apiFetch<any>("/financial/overview"),
  });
  const { data: rateCards = [] } = useQuery({
    queryKey: ["freight-rate-cards"],
    queryFn: () => apiFetch<any[]>("/freight/rate-cards"),
  });
  const { data: invoices = [] } = useQuery({
    queryKey: ["freight-invoices"],
    queryFn: () => apiFetch<any[]>("/freight/invoices"),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-mini-financial"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const createRcMut = useMutation({
    mutationFn: () =>
      apiFetch("/freight/rate-cards", {
        method: "POST",
        body: JSON.stringify({
          name: rcName,
          code: rcCode,
          base_rate: Number(rcBase),
          rate_per_km: Number(rcPerKm),
          rate_per_kg: Number(rcPerKg),
          fuel_surcharge_pct: Number(rcFuelPct),
          toll_allowance: Number(rcToll),
        }),
      }),
    onSuccess: () => {
      setRcName("");
      setRcCode("");
      setBanner({ tone: "info", text: "Rate card created. Compliance/Admin can approve it below." });
      qc.invalidateQueries({ queryKey: ["freight-rate-cards"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Failed to create rate card." }),
  });

  const approveRcMut = useMutation({
    mutationFn: (id: string) => apiFetch(`/freight/rate-cards/${id}/approve`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["freight-rate-cards"] });
    },
  });

  const createInvMut = useMutation({
    mutationFn: () =>
      apiFetch("/freight/invoices", {
        method: "POST",
        body: JSON.stringify({
          shipment_id: invShipId,
          rate_card_id: invRcId || undefined,
          invoice_number: invNum,
          base_freight_amount: Number(invBase),
          fuel_surcharge_amount: Number(invFuel),
          toll_amount: Number(invToll),
          total_billed_amount: Number(invTotal),
        }),
      }),
    onSuccess: () => {
      setInvNum("");
      setBanner({ tone: "info", text: "Freight invoice submitted and audited against contracted rates." });
      qc.invalidateQueries({ queryKey: ["freight-invoices"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Failed to audit invoice." }),
  });

  const decideInvMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "dispute" }) =>
      apiFetch(`/freight/invoices/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify({ reason: action === "dispute" ? "Rate card variance / duplicate review" : "Verified & approved" }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["freight-invoices"] });
      qc.invalidateQueries({ queryKey: ["financial-overview"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Action failed." }),
  });

  const shipments = shipmentsData?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Freight Audit & Rate Cards"
          description="Manage contracted carrier rate cards, audit freight invoices for overbilling and duplicate filings, and reconcile variances."
        />

        {banner && <AlertBanner tone={banner.tone}>{banner.text}</AlertBanner>}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KPIStatCard
            title="Active Rate Cards"
            value={overview?.active_rate_cards ?? 0}
            icon={<FileSpreadsheet className="w-5 h-5" />}
            tone="info"
          />
          <KPIStatCard
            title="Audited Invoices"
            value={overview?.total_freight_invoices ?? 0}
            subtitle={`$${(overview?.total_freight_billed ?? 0).toLocaleString()} billed`}
            icon={<CheckCircle2 className="w-5 h-5" />}
            tone="success"
          />
          <KPIStatCard
            title="Potential Overcharge"
            value={`$${(overview?.potential_overcharge ?? 0).toLocaleString()}`}
            icon={<ShieldAlert className="w-5 h-5" />}
            tone={(overview?.potential_overcharge ?? 0) > 0 ? "danger" : "success"}
          />
          <KPIStatCard
            title="Financial Discrepancies"
            value={overview?.financial_discrepancies_count ?? 0}
            icon={<ShieldAlert className="w-5 h-5" />}
            tone={(overview?.financial_discrepancies_count ?? 0) > 0 ? "warning" : "success"}
          />
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle>Create Freight Rate Card</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <input
                value={rcName}
                onChange={(e) => setRcName(e.target.value)}
                placeholder="Rate card name (e.g. West Corridor Contract)"
                className={INPUT_CLASSES}
              />
              <input
                value={rcCode}
                onChange={(e) => setRcCode(e.target.value)}
                placeholder="Code (e.g. RC-WEST-01)"
                className={INPUT_CLASSES}
              />
              <input
                value={rcBase}
                onChange={(e) => setRcBase(e.target.value)}
                type="number"
                placeholder="Base rate ($)"
                className={INPUT_CLASSES}
              />
              <input
                value={rcPerKm}
                onChange={(e) => setRcPerKm(e.target.value)}
                type="number"
                step="0.1"
                placeholder="Rate per km ($)"
                className={INPUT_CLASSES}
              />
              <input
                value={rcPerKg}
                onChange={(e) => setRcPerKg(e.target.value)}
                type="number"
                step="0.05"
                placeholder="Rate per kg ($)"
                className={INPUT_CLASSES}
              />
              <input
                value={rcFuelPct}
                onChange={(e) => setRcFuelPct(e.target.value)}
                type="number"
                placeholder="Fuel surcharge %"
                className={INPUT_CLASSES}
              />
              <input
                value={rcToll}
                onChange={(e) => setRcToll(e.target.value)}
                type="number"
                placeholder="Toll allowance ($)"
                className={INPUT_CLASSES}
              />
            </div>
            <Button
              size="sm"
              disabled={!rcName || !rcCode || createRcMut.isPending}
              onClick={() => createRcMut.mutate()}
            >
              <Plus className="w-3.5 h-3.5" />
              Create Rate Card
            </Button>
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>Submit &amp; Audit Freight Invoice</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <select
                value={invShipId}
                onChange={(e) => setInvShipId(e.target.value)}
                aria-label="Select shipment"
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
                value={invRcId}
                onChange={(e) => setInvRcId(e.target.value)}
                aria-label="Select rate card"
                className={SELECT_CLASSES}
              >
                <option value="">Auto-match transporter rate card</option>
                {rateCards.map((rc) => (
                  <option key={rc.id} value={rc.id}>
                    {rc.code} · {rc.name}
                  </option>
                ))}
              </select>
              <input
                value={invNum}
                onChange={(e) => setInvNum(e.target.value)}
                placeholder="Invoice number (e.g. FINV-1001)"
                className={INPUT_CLASSES}
              />
              <input
                value={invBase}
                onChange={(e) => setInvBase(e.target.value)}
                type="number"
                placeholder="Base freight ($)"
                className={INPUT_CLASSES}
              />
              <input
                value={invFuel}
                onChange={(e) => setInvFuel(e.target.value)}
                type="number"
                placeholder="Fuel surcharge ($)"
                className={INPUT_CLASSES}
              />
              <input
                value={invToll}
                onChange={(e) => setInvToll(e.target.value)}
                type="number"
                placeholder="Toll ($)"
                className={INPUT_CLASSES}
              />
              <input
                value={invTotal}
                onChange={(e) => setInvTotal(e.target.value)}
                type="number"
                placeholder="Total billed amount ($)"
                className={`${INPUT_CLASSES} sm:col-span-2`}
              />
            </div>
            <Button
              size="sm"
              disabled={!invShipId || !invNum || createInvMut.isPending}
              onClick={() => createInvMut.mutate()}
            >
              Submit &amp; Run Rate Audit
            </Button>
          </SurfaceCard>
        </div>

        <SurfaceCard>
          <SectionTitle>Freight Invoice Audit Queue ({invoices.length})</SectionTitle>
          {invoices.length === 0 ? (
            <EmptyState
              title="No freight invoices submitted yet"
              description="Submit a freight invoice above to reconcile contracted rates and detect overbilling or duplicate filings."
            />
          ) : (
            <div className="space-y-3">
              {invoices.map((inv: any) => (
                <div
                  key={inv.id}
                  className="p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/50 space-y-2 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-semibold text-sm text-[var(--text-primary)]">
                      {inv.invoice_number} ·{" "}
                      <Link
                        href={`/shipments/${inv.shipment_id}`}
                        className="text-[var(--accent-text)] hover:underline"
                      >
                        {inv.shipment_reference}
                      </Link>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={inv.audit_status} />
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => decideInvMut.mutate({ id: inv.id, action: "approve" })}
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => decideInvMut.mutate({ id: inv.id, action: "dispute" })}
                      >
                        Dispute
                      </Button>
                    </div>
                  </div>
                  <div className="grid sm:grid-cols-4 gap-2 text-[var(--text-secondary)]">
                    <div>Expected: {inv.currency} {inv.expected_amount}</div>
                    <div>Billed: {inv.currency} {inv.total_billed_amount}</div>
                    <div className={inv.variance_amount > 1 ? "text-[var(--status-fail-text)] font-semibold" : ""}>
                      Variance: {inv.currency} {inv.variance_amount}
                    </div>
                    <div>Fuel: {inv.currency} {inv.fuel_surcharge_amount} · Toll: {inv.currency} {inv.toll_amount}</div>
                  </div>
                  {inv.findings?.length > 0 && (
                    <div className="pt-1 space-y-1">
                      {inv.findings.map((f: any, idx: number) => (
                        <div key={idx} className="text-[11px] text-[var(--status-fail-text)]">
                          • [{f.code}] {f.title} — {f.recommended_action}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>

        <SurfaceCard>
          <SectionTitle>Contracted Rate Cards ({rateCards.length})</SectionTitle>
          {rateCards.length === 0 ? (
            <EmptyState title="No rate cards configured yet" />
          ) : (
            <div className="grid md:grid-cols-2 gap-3">
              {rateCards.map((rc: any) => (
                <div key={rc.id} className="p-3.5 rounded-xl border border-[var(--border)] text-xs space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--text-primary)]">
                      {rc.code} (v{rc.version_no}) · {rc.name}
                    </span>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={rc.approval_status} />
                      {rc.approval_status !== "approved" && (
                        <Button size="sm" variant="secondary" onClick={() => approveRcMut.mutate(rc.id)}>
                          Approve
                        </Button>
                      )}
                    </div>
                  </div>
                  <div className="text-[var(--text-secondary)]">
                    Base {rc.currency} {rc.base_rate} · {rc.rate_per_km}/km · {rc.rate_per_kg}/kg · Fuel {rc.fuel_surcharge_pct}% · Toll {rc.toll_allowance}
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
