"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch } from "@/lib/api";

export default function RouteIntelligencePage() {
  const qc = useQueryClient();
  const [gfName, setGfName] = useState("");
  const [gfLat, setGfLat] = useState("19.076");
  const [gfLng, setGfLng] = useState("72.8777");
  const [gfRadius, setGfRadius] = useState("1000");

  const { data: recentLocs = [] } = useQuery({
    queryKey: ["recent-locations"],
    queryFn: () => apiFetch<any[]>("/locations/recent"),
  });
  const { data: geofences = [] } = useQuery({
    queryKey: ["geofences"],
    queryFn: () => apiFetch<any[]>("/geofences"),
  });

  const addGfMut = useMutation({
    mutationFn: () =>
      apiFetch("/geofences", {
        method: "POST",
        body: JSON.stringify({
          name: gfName,
          center_lat: Number(gfLat),
          center_lng: Number(gfLng),
          radius_meters: Number(gfRadius) || 500,
        }),
      }),
    onSuccess: () => {
      setGfName("");
      qc.invalidateQueries({ queryKey: ["geofences"] });
    },
  });

  const deviations = recentLocs.filter((l) => l.deviation_flag);

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Route Intelligence & Geofencing"
          description="Monitor corridor deviations, stationary alerts, and facility geofence zones."
        />

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-4">
            <SectionTitle>Route Deviation Events ({deviations.length})</SectionTitle>
            {deviations.length === 0 ? (
              <EmptyState title="No route deviations detected" />
            ) : (
              <div className="space-y-2.5 text-xs">
                {deviations.map((d) => (
                  <div
                    key={d.id}
                    className="p-3 rounded-lg border border-[var(--status-fail-border)] bg-[var(--status-fail-bg)]/50 space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[var(--status-fail-text)] inline-flex items-center gap-1">
                        <AlertTriangle className="w-3.5 h-3.5" /> {d.shipment_reference}
                      </span>
                      <StatusBadge status="DELAYED" label={`${d.deviation_km} km off route`} />
                    </div>
                    <div className="text-[var(--text-secondary)]">
                      {d.location_name || `${d.lat}, ${d.lng}`} · Source: {d.source_type}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard className="space-y-4">
            <SectionTitle>Configured Geofences ({geofences.length})</SectionTitle>
            <div className="grid sm:grid-cols-4 gap-2 text-xs">
              <input
                value={gfName}
                onChange={(e) => setGfName(e.target.value)}
                placeholder="Zone name"
                className={`${INPUT_CLASSES} sm:col-span-2`}
              />
              <input
                value={gfRadius}
                onChange={(e) => setGfRadius(e.target.value)}
                placeholder="Radius (m)"
                type="number"
                className={INPUT_CLASSES}
              />
              <Button size="sm" disabled={!gfName} onClick={() => addGfMut.mutate()}>
                Add Zone
              </Button>
              <input
                value={gfLat}
                onChange={(e) => setGfLat(e.target.value)}
                placeholder="Lat"
                className={INPUT_CLASSES}
              />
              <input
                value={gfLng}
                onChange={(e) => setGfLng(e.target.value)}
                placeholder="Lng"
                className={INPUT_CLASSES}
              />
            </div>

            {geofences.length === 0 ? (
              <EmptyState title="No geofences defined yet" />
            ) : (
              <div className="space-y-2 text-xs">
                {geofences.map((g) => (
                  <div
                    key={g.id}
                    className="p-2.5 rounded-lg border border-[var(--border)] flex justify-between items-center"
                  >
                    <div>
                      <div className="font-semibold text-[var(--text-primary)] inline-flex items-center gap-1.5">
                        <ShieldCheck className="w-3.5 h-3.5 text-[var(--brand-primary)]" />
                        {g.name}
                      </div>
                      <div className="text-[var(--text-muted)] font-mono">
                        ({g.center_lat.toFixed(4)}, {g.center_lng.toFixed(4)}) · r={g.radius_meters}m
                      </div>
                    </div>
                    <StatusBadge status="ACTIVE" />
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

