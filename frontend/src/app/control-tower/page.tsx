"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Clock,
  Info,
  List,
  Map as MapIcon,
  Navigation,
  Radio,
  ShieldAlert,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ControlTowerMap } from "@/components/maps/ControlTowerMap";
import { KPIStatCard } from "@/components/ui/KPIStatCard";
import {
  Button,
  EmptyState,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { AlertBanner, RiskBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch } from "@/lib/api";

export default function ControlTowerPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [modeFilter, setModeFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [viewMode, setViewMode] = useState<"map" | "list">("map");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["control-tower", statusFilter, modeFilter, riskFilter],
    queryFn: () => {
      const p = new URLSearchParams();
      if (statusFilter) p.set("status", statusFilter);
      if (modeFilter) p.set("mode", modeFilter);
      if (riskFilter) p.set("risk_level", riskFilter);
      return apiFetch<any>(`/control-tower/summary?${p.toString()}`);
    },
    refetchInterval: 20_000,
  });

  const shipments = useMemo(() => data?.shipments || [], [data]);
  const selected = useMemo(
    () =>
      shipments.find((s: any) => s.shipment_id === selectedId) ||
      shipments[0] ||
      null,
    [shipments, selectedId]
  );

  const counts = data?.counts;

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Logistics Control Tower"
          description="Unified real-time operational visibility across shipments, planned vs observed routes, ETAs, geofences, and critical exceptions."
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter Control Tower by status"
                className={`${SELECT_CLASSES} text-xs`}
              >
                <option value="">All statuses</option>
                <option value="in_transit">In Transit</option>
                <option value="at_warehouse">At Warehouse</option>
                <option value="delayed">Delayed</option>
                <option value="delivered">Delivered</option>
                <option value="booked">Booked</option>
              </select>
              <select
                value={modeFilter}
                onChange={(e) => setModeFilter(e.target.value)}
                aria-label="Filter Control Tower by mode"
                className={`${SELECT_CLASSES} text-xs`}
              >
                <option value="">All modes</option>
                <option value="road">Road</option>
                <option value="sea">Sea</option>
                <option value="air">Air</option>
                <option value="rail">Rail</option>
              </select>
              <select
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value)}
                aria-label="Filter Control Tower by risk"
                className={`${SELECT_CLASSES} text-xs`}
              >
                <option value="">All risk tiers</option>
                <option value="high">High Priority</option>
                <option value="medium">Medium Priority</option>
                <option value="low">Low Priority</option>
              </select>
              <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] p-0.5">
                <Button
                  variant={viewMode === "map" ? "primary" : "ghost"}
                  size="sm"
                  onClick={() => setViewMode("map")}
                >
                  <MapIcon className="w-3.5 h-3.5" /> Map
                </Button>
                <Button
                  variant={viewMode === "list" ? "primary" : "ghost"}
                  size="sm"
                  onClick={() => setViewMode("list")}
                >
                  <List className="w-3.5 h-3.5" /> List
                </Button>
              </div>
            </div>
          }
        />

        {data?.tracking_disclaimer && (
          <AlertBanner tone="info">
            <span className="inline-flex items-center gap-1.5 text-xs">
              <Info className="w-3.5 h-3.5 shrink-0" />
              {data.tracking_disclaimer}
            </span>
          </AlertBanner>
        )}

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KPIStatCard
            title="Monitored Shipments"
            value={counts?.monitored_shipments ?? 0}
            subtitle={`${counts?.in_transit ?? 0} currently in transit`}
            icon={<Navigation className="w-5 h-5" />}
            tone="info"
          />
          <KPIStatCard
            title="Delayed / High ETA Risk"
            value={counts?.delayed ?? 0}
            subtitle={`${counts?.high_risk ?? 0} high review-priority`}
            icon={<Clock className="w-5 h-5" />}
            tone={counts?.delayed ? "danger" : "success"}
          />
          <KPIStatCard
            title="Route Deviations"
            value={counts?.route_deviations ?? 0}
            subtitle={`${counts?.stale_gps ?? 0} stale GPS (>6h)`}
            icon={<AlertTriangle className="w-5 h-5" />}
            tone={counts?.route_deviations ? "danger" : "info"}
          />
          <KPIStatCard
            title="Unauthorized Subcontracts"
            value={counts?.unauthorized_subcontracts ?? 0}
            subtitle="Requires reviewer authorization"
            icon={<ShieldAlert className="w-5 h-5" />}
            tone={counts?.unauthorized_subcontracts ? "warning" : "success"}
          />
        </div>

        {isLoading ? (
          <SurfaceCard>
            <div className="py-12 text-center text-sm text-[var(--text-muted)]">
              Loading Control Tower telemetry...
            </div>
          </SurfaceCard>
        ) : shipments.length === 0 ? (
          <SurfaceCard>
            <EmptyState
              title="No active shipments to display"
              description="Create shipments or load the demo dataset on the Dashboard to inspect routes and markers."
            />
          </SurfaceCard>
        ) : (
          <div className="grid lg:grid-cols-3 gap-6">
            {/* Map or List Main Canvas */}
            <div className="lg:col-span-2 space-y-4">
              {viewMode === "map" ? (
                <SurfaceCard className="p-3 space-y-3">
                  <ControlTowerMap
                    shipments={shipments}
                    facilities={data?.facilities || []}
                    geofences={data?.geofences || []}
                    selectedShipmentId={selected?.shipment_id}
                    onSelectShipment={(id) => setSelectedId(id)}
                  />
                  <div className="flex flex-wrap items-center gap-4 px-2 text-[11px] text-[var(--text-muted)]">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#3978E8]" /> In Transit
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#E8A23A]" /> At Warehouse
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#E35D6A]" /> Delayed / Deviation
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#18A879]" /> Delivered
                    </span>
                  </div>
                </SurfaceCard>
              ) : (
                <SurfaceCard padded={false} className="overflow-hidden">
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs">
                      <thead className="bg-[var(--bg-surface-secondary)] text-left border-b border-[var(--border)]">
                        <tr>
                          <th className="px-4 py-3">Shipment</th>
                          <th className="px-4 py-3">Corridor</th>
                          <th className="px-4 py-3">Status</th>
                          <th className="px-4 py-3">Telemetry Source</th>
                          <th className="px-4 py-3">Remaining</th>
                          <th className="px-4 py-3">Risk</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {shipments.map((s: any) => (
                          <tr
                            key={s.shipment_id}
                            onClick={() => setSelectedId(s.shipment_id)}
                            className="hover:bg-[var(--bg-surface-secondary)] cursor-pointer"
                          >
                            <td className="px-4 py-3 font-semibold text-[var(--accent-text)]">
                              {s.reference_number}
                            </td>
                            <td className="px-4 py-3">
                              {s.origin || "?"} → {s.destination || "?"}
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge status={s.operational_status} />
                            </td>
                            <td className="px-4 py-3">
                              {s.location_source} {s.is_simulated ? "(Simulated)" : ""}
                            </td>
                            <td className="px-4 py-3 font-mono">{s.remaining_distance_km} km</td>
                            <td className="px-4 py-3">
                              <RiskBadge score={s.risk_score} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </SurfaceCard>
              )}

              {/* Operational Alert Panels */}
              <div className="grid sm:grid-cols-2 gap-4">
                <SurfaceCard>
                  <SectionTitle>Route Deviation Alerts ({data?.panels?.deviations?.length ?? 0})</SectionTitle>
                  {(data?.panels?.deviations || []).length === 0 ? (
                    <div className="text-xs text-[var(--text-muted)]">No route deviations detected.</div>
                  ) : (
                    <div className="space-y-2 text-xs">
                      {data.panels.deviations.map((d: any) => (
                        <button
                          key={d.shipment_id}
                          type="button"
                          onClick={() => setSelectedId(d.shipment_id)}
                          className="w-full text-left p-2.5 rounded-lg border border-[var(--status-fail-border)] bg-[var(--status-fail-bg)]/50 cursor-pointer"
                        >
                          <div className="font-semibold text-[var(--status-fail-text)]">
                            {d.reference_number} · {d.deviation_km} km off corridor
                          </div>
                          <div className="text-[var(--text-secondary)]">
                            {d.location_name || "Observed ping"}
                          </div>
                        </button>
                      ))}
                    </div>
                  )}
                </SurfaceCard>

                <SurfaceCard>
                  <SectionTitle>Live Operational Feed</SectionTitle>
                  <div className="space-y-2 max-h-44 overflow-y-auto text-xs">
                    {(data?.panels?.live_feed || []).map((ev: any) => (
                      <div
                        key={ev.id}
                        className="flex items-start justify-between gap-2 pb-2 border-b border-[var(--border)] last:border-0"
                      >
                        <div className="min-w-0">
                          <span className="font-semibold text-[var(--accent-text)]">
                            {ev.shipment_reference}:{" "}
                          </span>
                          <span className="text-[var(--text-primary)]">{ev.title}</span>
                        </div>
                        <span className="text-[var(--text-muted)] shrink-0">
                          {new Date(ev.occurred_at).toLocaleTimeString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </SurfaceCard>
              </div>
            </div>

            {/* Control Tower Side Panel */}
            <SurfaceCard className="space-y-4 h-fit">
              <SectionTitle
                right={
                  selected && (
                    <Link
                      href={`/shipments/${selected.shipment_id}`}
                      className="text-xs font-medium text-[var(--accent-text)] hover:underline"
                    >
                      Open Workspace →
                    </Link>
                  )
                }
              >
                Selected Shipment Telemetry
              </SectionTitle>

              {!selected ? (
                <EmptyState title="Select a shipment marker on the map" />
              ) : (
                <div className="space-y-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-base font-semibold text-[var(--text-primary)]">
                      {selected.reference_number}
                    </span>
                    <StatusBadge status={selected.operational_status} />
                  </div>

                  {selected.is_simulated && (
                    <div className="px-2.5 py-1.5 rounded-lg bg-[var(--status-review-bg)] border border-[var(--status-review-border)] text-[var(--status-review-text)] font-medium">
                      Simulated Telemetry Position (Demo / Non-Live GPS)
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-2.5 bg-[var(--bg-surface-secondary)] p-3 rounded-xl border border-[var(--border)]">
                    <div>
                      <div className="text-[var(--text-muted)]">Origin → Destination</div>
                      <div className="font-medium text-[var(--text-primary)] mt-0.5">
                        {selected.origin || "?"} → {selected.destination || "?"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Current Location</div>
                      <div className="font-medium text-[var(--text-primary)] mt-0.5">
                        {selected.location_name || "Unknown"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Distance Completed</div>
                      <div className="font-mono font-medium text-[var(--text-primary)] mt-0.5">
                        {selected.completed_distance_km} km
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Remaining Distance</div>
                      <div className="font-mono font-medium text-[var(--text-primary)] mt-0.5">
                        {selected.remaining_distance_km} km
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Planned ETA</div>
                      <div className="text-[var(--text-primary)] mt-0.5">
                        {selected.planned_eta ? new Date(selected.planned_eta).toLocaleDateString() : "—"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Predicted ETA</div>
                      <div className="font-medium text-[var(--text-primary)] mt-0.5">
                        {selected.predicted_eta ? new Date(selected.predicted_eta).toLocaleDateString() : "—"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Transporter</div>
                      <div className="text-[var(--text-primary)] mt-0.5">
                        {selected.transporter_name || "—"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[var(--text-muted)]">Vehicle / Driver</div>
                      <div className="text-[var(--text-primary)] mt-0.5">
                        {selected.vehicle_reg || "—"} {selected.driver_name ? `(${selected.driver_name})` : ""}
                      </div>
                    </div>
                  </div>

                  <div className="space-y-1.5 pt-1">
                    <div className="flex items-center justify-between">
                      <span className="text-[var(--text-muted)]">Document Verification</span>
                      <StatusBadge status={selected.verification_status} />
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-[var(--text-muted)]">Open Exceptions</span>
                      <span className="font-semibold text-[var(--text-primary)]">
                        {selected.open_exceptions}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-[var(--text-muted)]">Custody Handovers</span>
                      <span className="font-semibold text-[var(--text-primary)]">
                        {selected.custody_count}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-[var(--text-muted)]">Last Ping</span>
                      <span className="inline-flex items-center gap-1 text-[var(--text-secondary)]">
                        <Radio className="w-3 h-3" />
                        {selected.last_ping_at
                          ? new Date(selected.last_ping_at).toLocaleString()
                          : "No ping"}
                      </span>
                    </div>
                  </div>

                  <div className="pt-2 flex gap-2">
                    <Link
                      href={`/tracking?shipment_id=${selected.shipment_id}`}
                      className="flex-1 text-center px-3 py-2 rounded-lg border border-[var(--border-strong)] hover:bg-[var(--bg-surface-secondary)] font-medium text-[var(--text-primary)]"
                    >
                      Playback &amp; Pings
                    </Link>
                    <Link
                      href={`/routes?shipment_id=${selected.shipment_id}`}
                      className="flex-1 text-center px-3 py-2 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] font-medium text-white"
                    >
                      Plan Route
                    </Link>
                  </div>
                </div>
              )}
            </SurfaceCard>
          </div>
        )}
      </div>
    </AppShell>
  );
}

