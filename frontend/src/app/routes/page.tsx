"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Route as RouteIcon, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ControlTowerMap } from "@/components/maps/ControlTowerMap";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { AlertBanner, StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch } from "@/lib/api";

function RoutePlanningInner() {
  const qc = useQueryClient();
  const params = useSearchParams();
  const [shipmentId, setShipmentId] = useState(params.get("shipment_id") || "");
  const [originName, setOriginName] = useState("Pune");
  const [destinationName, setDestinationName] = useState("Mumbai");
  const [transportMode, setTransportMode] = useState("road");
  const [vehicleType, setVehicleType] = useState("truck");
  const [stops, setStops] = useState<{ location_name: string; stop_type: string }[]>([
    { location_name: "JNPT", stop_type: "warehouse" },
  ]);
  const [planned, setPlanned] = useState<any>(null);
  const [selectedStrategy, setSelectedStrategy] = useState("fastest");
  const [msg, setMsg] = useState<string | null>(null);

  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-dropdown"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const { data: savedRoutes = [] } = useQuery({
    queryKey: ["saved-routes"],
    queryFn: () => apiFetch<any[]>("/routes"),
  });

  const planMut = useMutation({
    mutationFn: (saveStrategy?: string) =>
      apiFetch<any>("/routes/plan", {
        method: "POST",
        body: JSON.stringify({
          shipment_id: shipmentId || null,
          origin_name: originName,
          destination_name: destinationName,
          transport_mode: transportMode,
          vehicle_type: vehicleType,
          stops,
          save_strategy: saveStrategy || null,
        }),
      }),
    onSuccess: (res, saveStrategy) => {
      setPlanned(res);
      if (saveStrategy) {
        setMsg(`Saved '${saveStrategy}' route to shipment.`);
        qc.invalidateQueries({ queryKey: ["saved-routes"] });
      } else {
        setMsg(null);
      }
    },
  });

  const activeOpt =
    planned?.options?.find((o: any) => o.strategy === selectedStrategy) || planned?.options?.[0];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Route Planning & Optimization"
        description="Compare Fastest, Shortest (multi-stop optimized), and Cost-Efficient corridors with distance, travel duration, and cost estimates."
      />

      {msg && <AlertBanner tone="pass">{msg}</AlertBanner>}

      <div className="grid lg:grid-cols-3 gap-6">
        <SurfaceCard className="space-y-4">
          <SectionTitle>Route Parameters</SectionTitle>
          <div className="space-y-3 text-xs">
            <div>
              <label className="block font-medium text-[var(--text-primary)] mb-1">
                Link to Shipment (Optional)
              </label>
              <select
                aria-label="Link to shipment"
                value={shipmentId}
                onChange={(e) => setShipmentId(e.target.value)}
                className={`${SELECT_CLASSES} w-full`}
              >
                <option value="">Standalone route simulation</option>
                {(shipmentsData?.items || []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.reference_number} ({s.origin_country || "?"} → {s.destination_country || "?"})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-medium text-[var(--text-primary)] mb-1">Origin</label>
              <input
                value={originName}
                onChange={(e) => setOriginName(e.target.value)}
                className={INPUT_CLASSES}
                placeholder="Pune"
              />
            </div>

            <div>
              <label className="block font-medium text-[var(--text-primary)] mb-1">
                Destination
              </label>
              <input
                value={destinationName}
                onChange={(e) => setDestinationName(e.target.value)}
                className={INPUT_CLASSES}
                placeholder="Mumbai"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-medium text-[var(--text-primary)] mb-1">Mode</label>
                <select
                  aria-label="Transport mode"
                  value={transportMode}
                  onChange={(e) => setTransportMode(e.target.value)}
                  className={`${SELECT_CLASSES} w-full`}
                >
                  <option value="road">Road</option>
                  <option value="sea">Sea</option>
                  <option value="air">Air</option>
                  <option value="rail">Rail</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-[var(--text-primary)] mb-1">
                  Vehicle Type
                </label>
                <select
                  aria-label="Vehicle type"
                  value={vehicleType}
                  onChange={(e) => setVehicleType(e.target.value)}
                  className={`${SELECT_CLASSES} w-full`}
                >
                  <option value="truck">Truck</option>
                  <option value="container_trailer">Container Trailer</option>
                  <option value="van">Van</option>
                  <option value="vessel">Vessel</option>
                </select>
              </div>
            </div>

            <div className="space-y-2 pt-1">
              <div className="flex items-center justify-between">
                <span className="font-medium text-[var(--text-primary)]">
                  Intermediate Stops ({stops.length})
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setStops((prev) => [...prev, { location_name: "", stop_type: "waypoint" }])
                  }
                  className="inline-flex items-center gap-1 text-[var(--accent-text)] hover:underline cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" /> Add Stop
                </button>
              </div>
              {stops.map((st, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    value={st.location_name}
                    onChange={(e) =>
                      setStops((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, location_name: e.target.value } : item
                        )
                      )
                    }
                    placeholder="Stop city or hub..."
                    className={INPUT_CLASSES}
                  />
                  <button
                    type="button"
                    aria-label="Remove stop"
                    onClick={() => setStops((prev) => prev.filter((_, i) => i !== idx))}
                    className="p-2 text-[var(--text-muted)] hover:text-[var(--status-fail-text)] cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>

            <Button
              onClick={() => planMut.mutate(undefined)}
              disabled={!originName || !destinationName || planMut.isPending}
              className="w-full"
            >
              <RouteIcon className="w-4 h-4" />
              {planMut.isPending ? "Calculating Routes..." : "Compare Optimal Routes"}
            </Button>
          </div>
        </SurfaceCard>

        <div className="lg:col-span-2 space-y-5">
          {planned ? (
            <>
              <div className="grid sm:grid-cols-3 gap-4">
                {planned.options.map((opt: any) => {
                  const active = opt.strategy === (activeOpt?.strategy || "fastest");
                  return (
                    <div
                      key={opt.strategy}
                      onClick={() => setSelectedStrategy(opt.strategy)}
                      className={`p-4 rounded-xl border cursor-pointer transition-all space-y-2 ${
                        active
                          ? "bg-[var(--brand-primary-soft)]/50 border-[var(--brand-primary)] shadow-sm"
                          : "bg-[var(--bg-surface)] border-[var(--border)] hover:border-[var(--border-strong)]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-sm text-[var(--text-primary)] capitalize">
                          {opt.strategy.replace(/_/g, " ")}
                        </span>
                        <StatusBadge status={opt.provider_used} showIcon={false} />
                      </div>
                      <div className="grid grid-cols-3 gap-1 text-xs pt-1">
                        <div>
                          <div className="text-[var(--text-muted)]">Distance</div>
                          <div className="font-semibold text-[var(--text-primary)]">
                            {opt.distance_km} km
                          </div>
                        </div>
                        <div>
                          <div className="text-[var(--text-muted)]">Duration</div>
                          <div className="font-semibold text-[var(--text-primary)]">
                            {Math.round(opt.duration_min / 60)}h {opt.duration_min % 60}m
                          </div>
                        </div>
                        <div>
                          <div className="text-[var(--text-muted)]">Est. Cost</div>
                          <div className="font-semibold text-[var(--text-primary)]">
                            \${opt.estimated_cost}
                          </div>
                        </div>
                      </div>
                      <p className="text-[11px] text-[var(--text-secondary)]">{opt.suitability}</p>
                      {shipmentId && (
                        <Button
                          size="sm"
                          variant={active ? "primary" : "secondary"}
                          onClick={(e) => {
                            e.stopPropagation();
                            planMut.mutate(opt.strategy);
                          }}
                        >
                          Assign to Shipment
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>

              {activeOpt && (
                <SurfaceCard className="p-3 space-y-2">
                  <ControlTowerMap
                    heightClass="h-[360px]"
                    shipments={[
                      {
                        shipment_id: "preview",
                        reference_number: activeOpt.name,
                        operational_status: "in_transit",
                        risk_score: 0,
                        lat: planned.origin.lat,
                        lng: planned.origin.lng,
                        location_name: planned.origin.name,
                        is_simulated: true,
                        deviation_flag: false,
                        polyline: activeOpt.polyline,
                      },
                    ]}
                  />
                  <div className="text-[11px] text-[var(--text-muted)] px-1">
                    Assumptions: Mode {activeOpt.assumptions?.mode}, avg speed{" "}
                    {activeOpt.assumptions?.avg_speed_kmh} km/h, toll overhead{" "}
                    {activeOpt.assumptions?.toll_overhead_pct}%.
                  </div>
                </SurfaceCard>
              )}
            </>
          ) : (
            <SurfaceCard>
              <EmptyState
                title="Compare multi-stop route strategies"
                description='Enter origin, destination, and stops on the left, then click "Compare Optimal Routes".'
              />
            </SurfaceCard>
          )}

          <SurfaceCard>
            <SectionTitle>Active Saved Routes ({savedRoutes.length})</SectionTitle>
            {savedRoutes.length === 0 ? (
              <EmptyState title="No routes assigned to shipments yet" />
            ) : (
              <div className="space-y-2 text-xs">
                {savedRoutes.map((r) => (
                  <div
                    key={r.id}
                    className="p-3 rounded-lg border border-[var(--border)] flex flex-wrap items-center justify-between gap-2"
                  >
                    <div>
                      <div className="font-semibold text-[var(--text-primary)]">{r.name}</div>
                      <div className="text-[var(--text-muted)]">
                        {r.total_distance_km} km · {Math.round(r.estimated_duration_min)} min ·
                        Strategy: {r.optimization_strategy}
                      </div>
                    </div>
                    <StatusBadge status={r.provider_used} showIcon={false} />
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>
        </div>
      </div>
    </div>
  );
}

export default function RoutesPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="text-sm text-[var(--text-muted)]">Loading routes...</div>}>
        <RoutePlanningInner />
      </Suspense>
    </AppShell>
  );
}

