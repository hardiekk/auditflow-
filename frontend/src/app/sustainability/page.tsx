"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Leaf, RotateCcw, TrendingDown } from "lucide-react";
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

export default function SustainabilityAndReturnsPage() {
  const qc = useQueryClient();
  const [msg, setMsg] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  // Carbon calculator
  const [carbShipId, setCarbShipId] = useState("");
  const [carbDist, setCarbDist] = useState("1200");
  const [carbTonnes, setCarbTonnes] = useState("5");
  const [carbMode, setCarbMode] = useState("road");

  // Reverse logistics
  const [retShipId, setRetShipId] = useState("");
  const [rmaNum, setRmaNum] = useState("");
  const [retReason, setRetReason] = useState("damaged_cargo");
  const [retCost, setRetCost] = useState("180");

  const { data: carbonData } = useQuery({
    queryKey: ["carbon-records"],
    queryFn: () => apiFetch<any>("/sustainability/carbon"),
  });
  const { data: returns = [] } = useQuery({
    queryKey: ["reverse-returns"],
    queryFn: () => apiFetch<any[]>("/reverse-logistics/returns"),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-mini-sust"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const calcCarbonMut = useMutation({
    mutationFn: () =>
      apiFetch("/sustainability/carbon/calculate", {
        method: "POST",
        body: JSON.stringify({
          shipment_id: carbShipId,
          distance_km: Number(carbDist),
          weight_tonnes: Number(carbTonnes),
          transport_mode: carbMode,
        }),
      }),
    onSuccess: () => {
      setMsg({ tone: "info", text: "Carbon footprint estimated using documented GLEC/DEFRA factors." });
      qc.invalidateQueries({ queryKey: ["carbon-records"] });
    },
  });

  const createRetMut = useMutation({
    mutationFn: () =>
      apiFetch("/reverse-logistics/returns", {
        method: "POST",
        body: JSON.stringify({
          original_shipment_id: retShipId,
          rma_number: rmaNum,
          reason: retReason,
          reverse_freight_cost: Number(retCost),
        }),
      }),
    onSuccess: () => {
      setRmaNum("");
      setMsg({ tone: "info", text: "Return authorization created." });
      qc.invalidateQueries({ queryKey: ["reverse-returns"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Failed to create RMA." }),
  });

  const closeRetMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/reverse-logistics/returns/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: "closed",
          condition_grade: "restockable",
          restocking_outcome: "Returned to primary warehouse inventory",
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reverse-returns"] }),
  });

  const records = carbonData?.records ?? [];
  const shipments = shipmentsData?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Sustainability & Reverse Logistics"
          description="Estimate shipment CO2e emissions with documented GLEC/DEFRA factors, compare lower-emission modes, and manage return authorizations (RMAs)."
        />

        {msg && <AlertBanner tone={msg.tone}>{msg.text}</AlertBanner>}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <KPIStatCard
            title="Estimated CO2e Footprint"
            value={`${carbonData?.total_estimated_co2e_kg ?? 0} kg`}
            icon={<Leaf className="w-5 h-5" />}
            tone="success"
          />
          <KPIStatCard
            title="Potential Mode-Shift Savings"
            value={`${carbonData?.potential_mode_shift_savings_kg ?? 0} kg`}
            icon={<TrendingDown className="w-5 h-5" />}
            tone="info"
          />
          <KPIStatCard
            title="Reverse Logistics RMAs"
            value={returns.length}
            icon={<RotateCcw className="w-5 h-5" />}
            tone="warning"
          />
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle>Calculate Shipment Carbon Footprint</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <select value={carbShipId} onChange={(e) => setCarbShipId(e.target.value)} aria-label="Carbon shipment" className={SELECT_CLASSES}>
                <option value="">Select shipment...</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.reference_number}
                  </option>
                ))}
              </select>
              <select value={carbMode} onChange={(e) => setCarbMode(e.target.value)} aria-label="Mode" className={SELECT_CLASSES}>
                <option value="air">Air Freight (0.602 kg/tkm)</option>
                <option value="road">Road Truck (0.062 kg/tkm)</option>
                <option value="rail">Rail Freight (0.022 kg/tkm)</option>
                <option value="sea">Sea Freight (0.016 kg/tkm)</option>
              </select>
              <input value={carbDist} onChange={(e) => setCarbDist(e.target.value)} type="number" placeholder="Distance (km)" className={INPUT_CLASSES} />
              <input value={carbTonnes} onChange={(e) => setCarbTonnes(e.target.value)} type="number" placeholder="Weight (tonnes)" className={INPUT_CLASSES} />
            </div>
            <Button size="sm" disabled={!carbShipId || calcCarbonMut.isPending} onClick={() => calcCarbonMut.mutate()}>
              Estimate Emissions
            </Button>
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>Create Reverse Logistics Return (RMA)</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <select value={retShipId} onChange={(e) => setRetShipId(e.target.value)} aria-label="Return shipment" className={SELECT_CLASSES}>
                <option value="">Select original shipment...</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.reference_number}
                  </option>
                ))}
              </select>
              <input value={rmaNum} onChange={(e) => setRmaNum(e.target.value)} placeholder="RMA # (e.g. RMA-1001)" className={INPUT_CLASSES} />
              <select value={retReason} onChange={(e) => setRetReason(e.target.value)} aria-label="Return reason" className={SELECT_CLASSES}>
                <option value="damaged_cargo">Damaged Cargo</option>
                <option value="wrong_item">Wrong Item</option>
                <option value="quality_reject">Quality Rejection</option>
                <option value="reusable_packaging">Reusable Packaging Return</option>
              </select>
              <input value={retCost} onChange={(e) => setRetCost(e.target.value)} type="number" placeholder="Reverse freight cost ($)" className={INPUT_CLASSES} />
            </div>
            <Button size="sm" disabled={!retShipId || !rmaNum || createRetMut.isPending} onClick={() => createRetMut.mutate()}>
              Authorize Return
            </Button>
          </SurfaceCard>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard>
            <SectionTitle>Carbon Estimates &amp; Documented Assumptions ({records.length})</SectionTitle>
            {records.length === 0 ? (
              <EmptyState title="No carbon calculations recorded" />
            ) : (
              <div className="space-y-2.5 text-xs">
                {records.map((r: any) => (
                  <div key={r.id} className="p-3 rounded-xl border border-[var(--border)] space-y-1">
                    <div className="flex justify-between font-semibold text-[var(--text-primary)]">
                      <span>
                        <Link href={`/shipments/${r.shipment_id}`} className="text-[var(--accent-text)] hover:underline">
                          {r.shipment_reference}
                        </Link>{" "}
                        · {r.transport_mode.toUpperCase()}
                      </span>
                      <span>{r.estimated_co2e_kg} kg CO2e</span>
                    </div>
                    <div className="text-[var(--text-secondary)]">
                      Alternative ({r.lower_emission_alternative_mode}): {r.alternative_co2e_kg} kg CO2e · Source: {r.emission_factor_source}
                    </div>
                    <div className="text-[11px] text-[var(--text-muted)]">{r.assumptions_text}</div>
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle>Return Shipments ({returns.length})</SectionTitle>
            {returns.length === 0 ? (
              <EmptyState title="No return shipments active" />
            ) : (
              <div className="space-y-2.5 text-xs">
                {returns.map((r: any) => (
                  <div key={r.id} className="p-3 rounded-xl border border-[var(--border)] flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-[var(--text-primary)]">
                        {r.rma_number} · {r.shipment_reference} ({r.reason.replace(/_/g, " ")})
                      </div>
                      <div className="text-[var(--text-secondary)]">
                        Reverse Cost: {r.currency} {r.reverse_freight_cost} · Condition: {r.condition_grade}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={r.status} />
                      {r.status !== "closed" && (
                        <Button size="sm" variant="secondary" onClick={() => closeRetMut.mutate(r.id)}>
                          Inspect &amp; Close
                        </Button>
                      )}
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
