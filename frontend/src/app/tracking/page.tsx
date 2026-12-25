"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MapPin, Radio } from "lucide-react";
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

function LiveTrackingInner() {
  const qc = useQueryClient();
  const params = useSearchParams();
  const [shipmentId, setShipmentId] = useState(params.get("shipment_id") || "");
  const [lat, setLat] = useState("18.95");
  const [lng, setLng] = useState("72.95");
  const [locName, setLocName] = useState("JNPT Port Gate");
  const [sourceType, setSourceType] = useState("manual");
  const [alerts, setAlerts] = useState<string[]>([]);
  const [playbackIdx, setPlaybackIdx] = useState<number | null>(null);

  const { data: shipmentsData } = useQuery({
    queryKey: ["tracking-shipments"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const activeShipId = shipmentId || shipmentsData?.items?.[0]?.id || "";

  const { data: observations = [] } = useQuery({
    queryKey: ["shipment-locations", activeShipId],
    queryFn: () => apiFetch<any[]>(`/shipments/${activeShipId}/locations`),
    enabled: Boolean(activeShipId),
  });

  const { data: routes = [] } = useQuery({
    queryKey: ["shipment-routes", activeShipId],
    queryFn: () => apiFetch<any[]>(`/routes?shipment_id=${activeShipId}`),
    enabled: Boolean(activeShipId),
  });

  const recordPingMut = useMutation({
    mutationFn: () =>
      apiFetch<{ observation: any; alerts: string[] }>(
        `/shipments/${activeShipId}/locations`,
        {
          method: "POST",
          body: JSON.stringify({
            lat: Number(lat),
            lng: Number(lng),
            location_name: locName,
            source_type: sourceType,
            is_simulated: sourceType === "demo_simulated",
          }),
        }
      ),
    onSuccess: (res) => {
      setAlerts(res.alerts || []);
      setPlaybackIdx(null);
      qc.invalidateQueries({ queryKey: ["shipment-locations", activeShipId] });
      qc.invalidateQueries({ queryKey: ["control-tower"] });
    },
  });

  const shownObs =
    playbackIdx !== null && observations[playbackIdx]
      ? observations[playbackIdx]
      : observations[observations.length - 1];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Tracking & Route Playback"
        description="Inspect historical and latest shipment coordinates, playback route progress, and record location observations with geofence and route-deviation evaluation."
        actions={
          <select
            value={activeShipId}
            onChange={(e) => {
              setShipmentId(e.target.value);
              setPlaybackIdx(null);
            }}
            aria-label="Select shipment for tracking"
            className={`${SELECT_CLASSES} text-xs`}
          >
            {(shipmentsData?.items || []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.reference_number} ({s.origin_country || "?"} → {s.destination_country || "?"})
              </option>
            ))}
          </select>
        }
      />

      {alerts.length > 0 && (
        <AlertBanner tone="review">{alerts.join(" · ")}</AlertBanner>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4">
          <SurfaceCard className="p-3 space-y-3">
            <ControlTowerMap
              heightClass="h-[380px]"
              shipments={
                shownObs
                  ? [
                      {
                        shipment_id: activeShipId,
                        reference_number: shownObs.location_name || "Observed Position",
                        operational_status: shownObs.deviation_flag ? "delayed" : "in_transit",
                        risk_score: 0,
                        lat: shownObs.lat,
                        lng: shownObs.lng,
                        location_name: shownObs.location_name,
                        is_simulated: shownObs.is_simulated,
                        deviation_flag: shownObs.deviation_flag,
                        polyline: routes[0]?.polyline || [],
                      },
                    ]
                  : []
              }
            />

            {observations.length > 1 && (
              <div className="px-2 space-y-1">
                <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                  <span>Route History Playback</span>
                  <span>
                    Ping {(playbackIdx ?? observations.length - 1) + 1} of {observations.length}
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={observations.length - 1}
                  value={playbackIdx ?? observations.length - 1}
                  onChange={(e) => setPlaybackIdx(Number(e.target.value))}
                  aria-label="Route playback timeline"
                  className="w-full accent-[var(--brand-primary)]"
                />
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle>Location Observations ({observations.length})</SectionTitle>
            {observations.length === 0 ? (
              <EmptyState title="No location observations recorded for this shipment" />
            ) : (
              <div className="space-y-2 text-xs max-h-64 overflow-y-auto">
                {observations.map((o: any) => (
                  <div
                    key={o.id}
                    className="p-3 rounded-lg border border-[var(--border)] flex flex-wrap items-center justify-between gap-2"
                  >
                    <div className="space-y-0.5">
                      <div className="font-semibold text-[var(--text-primary)] inline-flex items-center gap-1.5">
                        <MapPin className="w-3.5 h-3.5 text-[var(--brand-primary)]" />
                        {o.location_name || `${o.lat.toFixed(4)}, ${o.lng.toFixed(4)}`}
                      </div>
                      <div className="text-[var(--text-muted)] font-mono">
                        ({o.lat.toFixed(4)}, {o.lng.toFixed(4)}) · Source: {o.source_type}
                        {o.is_simulated ? " [Simulated]" : ""}
                        {o.deviation_km !== null ? ` · Corridor offset ${o.deviation_km} km` : ""}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {o.deviation_flag && <StatusBadge status="DELAYED" label="Deviation" />}
                      <span className="text-[var(--text-muted)]">
                        {new Date(o.observed_at).toLocaleString()}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>
        </div>

        <SurfaceCard className="space-y-4 h-fit">
          <SectionTitle>Record Location Observation</SectionTitle>
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-medium mb-1">Latitude</label>
                <input
                  aria-label="Latitude"
                  value={lat}
                  onChange={(e) => setLat(e.target.value)}
                  className={INPUT_CLASSES}
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Longitude</label>
                <input
                  aria-label="Longitude"
                  value={lng}
                  onChange={(e) => setLng(e.target.value)}
                  className={INPUT_CLASSES}
                />
              </div>
            </div>
            <div>
              <label className="block font-medium mb-1">Location Name</label>
              <input
                aria-label="Location Name"
                value={locName}
                onChange={(e) => setLocName(e.target.value)}
                className={INPUT_CLASSES}
              />
            </div>
            <div>
              <label className="block font-medium mb-1">Telemetry Source</label>
              <select
                aria-label="Telemetry Source"
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value)}
                className={`${SELECT_CLASSES} w-full`}
              >
                <option value="manual">Manual Check-In</option>
                <option value="demo_simulated">Simulated Demo Ping</option>
                <option value="gps">Authorized GPS Feed</option>
                <option value="carrier_api">Carrier API</option>
              </select>
            </div>
            <Button
              size="sm"
              disabled={!activeShipId || recordPingMut.isPending}
              onClick={() => recordPingMut.mutate()}
              className="w-full"
            >
              <Radio className="w-3.5 h-3.5" />
              Record Position Ping
            </Button>
          </div>
        </SurfaceCard>
      </div>
    </div>
  );
}

export default function TrackingPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="text-sm text-[var(--text-muted)]">Loading tracking...</div>}>
        <LiveTrackingInner />
      </Suspense>
    </AppShell>
  );
}

