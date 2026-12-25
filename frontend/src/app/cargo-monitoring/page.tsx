"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, AlertTriangle, CheckCircle2, Radio, Thermometer } from "lucide-react";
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

export default function CargoMonitoringPage() {
  const qc = useQueryClient();
  const [msg, setMsg] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  // Device registration
  const [devUid, setDevUid] = useState("");
  const [devShipId, setDevShipId] = useState("");
  const [tempMin, setTempMin] = useState("2");
  const [tempMax, setTempMax] = useState("8");
  const [isSimDev, setIsSimDev] = useState(true);

  // Cargo inspection
  const [inspShipId, setInspShipId] = useState("");
  const [inspectorName, setInspectorName] = useState("");
  const [sealNo, setSealNo] = useState("");
  const [sealIntact, setSealIntact] = useState(true);
  const [pkgCond, setPkgCond] = useState("intact");
  const [qtyExp, setQtyExp] = useState("100");
  const [qtyObs, setQtyObs] = useState("100");
  const [damageFlag, setDamageFlag] = useState(false);

  const { data: devices = [] } = useQuery({
    queryKey: ["iot-devices"],
    queryFn: () => apiFetch<any[]>("/iot/devices"),
  });
  const { data: telemetry = [] } = useQuery({
    queryKey: ["iot-telemetry"],
    queryFn: () => apiFetch<any[]>("/iot/telemetry"),
  });
  const { data: incidents = [] } = useQuery({
    queryKey: ["cargo-incidents"],
    queryFn: () => apiFetch<any[]>("/cargo/incidents"),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-mini-iot"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const regDeviceMut = useMutation({
    mutationFn: () =>
      apiFetch("/iot/devices", {
        method: "POST",
        body: JSON.stringify({
          device_uid: devUid,
          assigned_shipment_id: devShipId || null,
          temp_min_c: Number(tempMin),
          temp_max_c: Number(tempMax),
          is_simulated_device: isSimDev,
        }),
      }),
    onSuccess: () => {
      setDevUid("");
      setMsg({ tone: "info", text: "IoT sensor registered." });
      qc.invalidateQueries({ queryKey: ["iot-devices"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Failed to register device." }),
  });

  const simMut = useMutation({
    mutationFn: ({ id, trigger_excursion }: { id: string; trigger_excursion: boolean }) =>
      apiFetch(`/iot/devices/${id}/simulate`, {
        method: "POST",
        body: JSON.stringify({ trigger_excursion }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["iot-telemetry"] });
      qc.invalidateQueries({ queryKey: ["cargo-incidents"] });
      qc.invalidateQueries({ queryKey: ["iot-devices"] });
    },
  });

  const inspMut = useMutation({
    mutationFn: () =>
      apiFetch("/cargo/inspections", {
        method: "POST",
        body: JSON.stringify({
          shipment_id: inspShipId,
          inspector_name: inspectorName,
          seal_number: sealNo || null,
          seal_intact: sealIntact,
          packaging_condition: pkgCond,
          quantity_expected: Number(qtyExp),
          quantity_observed: Number(qtyObs),
          damage_detected: damageFlag,
        }),
      }),
    onSuccess: () => {
      setInspectorName("");
      setSealNo("");
      setMsg({ tone: "info", text: "Cargo inspection recorded." });
      qc.invalidateQueries({ queryKey: ["cargo-incidents"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Failed to record inspection." }),
  });

  const resolveIncMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/cargo/incidents/${id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ corrective_action: "Verified cargo condition and documented claim/rework." }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cargo-incidents"] }),
  });

  const shipments = shipmentsData?.items ?? [];
  const excursionsCount = telemetry.filter((t) => t.excursion_flag).length;
  const openIncidents = incidents.filter((i) => i.status !== "resolved").length;

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="IoT, Cold-Chain & Cargo Monitoring"
          description="Monitor temperature, humidity, shock/door telemetry, seal integrity, and cargo condition incidents. Simulator readings are explicitly labeled."
        />

        {msg && <AlertBanner tone={msg.tone}>{msg.text}</AlertBanner>}

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <KPIStatCard title="Registered Sensors" value={devices.length} icon={<Radio className="w-5 h-5" />} tone="info" />
          <KPIStatCard title="Telemetry Readings" value={telemetry.length} icon={<Thermometer className="w-5 h-5" />} tone="info" />
          <KPIStatCard
            title="Cold-Chain Excursions"
            value={excursionsCount}
            icon={<AlertTriangle className="w-5 h-5" />}
            tone={excursionsCount > 0 ? "danger" : "success"}
          />
          <KPIStatCard
            title="Open Cargo Incidents"
            value={openIncidents}
            icon={<Activity className="w-5 h-5" />}
            tone={openIncidents > 0 ? "warning" : "success"}
          />
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle>Register IoT / Cold-Chain Sensor</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <input
                value={devUid}
                onChange={(e) => setDevUid(e.target.value)}
                placeholder="Sensor UID (e.g. SENS-COLD-01)"
                className={INPUT_CLASSES}
              />
              <select
                value={devShipId}
                onChange={(e) => setDevShipId(e.target.value)}
                aria-label="Assign shipment"
                className={SELECT_CLASSES}
              >
                <option value="">Unassigned (standby)</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.reference_number}
                  </option>
                ))}
              </select>
              <input
                value={tempMin}
                onChange={(e) => setTempMin(e.target.value)}
                type="number"
                placeholder="Min Temp (°C)"
                className={INPUT_CLASSES}
              />
              <input
                value={tempMax}
                onChange={(e) => setTempMax(e.target.value)}
                type="number"
                placeholder="Max Temp (°C)"
                className={INPUT_CLASSES}
              />
              <label className="inline-flex items-center gap-2 sm:col-span-2">
                <input
                  type="checkbox"
                  checked={isSimDev}
                  onChange={(e) => setIsSimDev(e.target.checked)}
                />
                Mark as Simulated / Sandbox Device (when physical hardware is unavailable)
              </label>
            </div>
            <Button
              size="sm"
              disabled={!devUid || regDeviceMut.isPending}
              onClick={() => regDeviceMut.mutate()}
            >
              Register Sensor
            </Button>
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>Record Cargo Condition &amp; Seal Inspection</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <select
                value={inspShipId}
                onChange={(e) => setInspShipId(e.target.value)}
                aria-label="Inspection shipment"
                className={SELECT_CLASSES}
              >
                <option value="">Select shipment...</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.reference_number}
                  </option>
                ))}
              </select>
              <input
                value={inspectorName}
                onChange={(e) => setInspectorName(e.target.value)}
                placeholder="Inspector name"
                className={INPUT_CLASSES}
              />
              <input
                value={sealNo}
                onChange={(e) => setSealNo(e.target.value)}
                placeholder="Seal number"
                className={INPUT_CLASSES}
              />
              <select
                value={pkgCond}
                onChange={(e) => setPkgCond(e.target.value)}
                aria-label="Packaging condition"
                className={SELECT_CLASSES}
              >
                <option value="intact">Packaging: Intact</option>
                <option value="minor_wear">Packaging: Minor Wear</option>
                <option value="damaged">Packaging: Damaged</option>
                <option value="wet">Packaging: Wet / Contaminated</option>
              </select>
              <input
                value={qtyExp}
                onChange={(e) => setQtyExp(e.target.value)}
                type="number"
                placeholder="Expected qty"
                className={INPUT_CLASSES}
              />
              <input
                value={qtyObs}
                onChange={(e) => setQtyObs(e.target.value)}
                type="number"
                placeholder="Observed qty"
                className={INPUT_CLASSES}
              />
              <div className="flex items-center gap-4 sm:col-span-2">
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={sealIntact}
                    onChange={(e) => setSealIntact(e.target.checked)}
                  />
                  Seal Intact
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={damageFlag}
                    onChange={(e) => setDamageFlag(e.target.checked)}
                  />
                  Damage Detected
                </label>
              </div>
            </div>
            <Button
              size="sm"
              disabled={!inspShipId || !inspectorName || inspMut.isPending}
              onClick={() => inspMut.mutate()}
            >
              Submit Cargo Inspection
            </Button>
          </SurfaceCard>
        </div>

        <SurfaceCard>
          <SectionTitle>Registered IoT Devices &amp; Simulator Controls ({devices.length})</SectionTitle>
          {devices.length === 0 ? (
            <EmptyState title="No IoT sensors registered yet" />
          ) : (
            <div className="space-y-2.5 text-xs">
              {devices.map((d: any) => (
                <div
                  key={d.id}
                  className="p-3 rounded-xl border border-[var(--border)] flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <div className="font-semibold text-[var(--text-primary)]">
                      {d.device_uid} · Threshold {d.temp_min_c}°C–{d.temp_max_c}°C{" "}
                      {d.is_simulated_device && <StatusBadge status="review" label="Simulated Device" />}
                    </div>
                    <div className="text-[var(--text-secondary)]">
                      Shipment: {d.shipment_reference || "Unassigned"} · Last seen:{" "}
                      {d.last_seen_at ? new Date(d.last_seen_at).toLocaleString() : "Never"}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => simMut.mutate({ id: d.id, trigger_excursion: false })}
                    >
                      Simulate Normal
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => simMut.mutate({ id: d.id, trigger_excursion: true })}
                    >
                      Simulate Excursion
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard>
            <SectionTitle>Recent Telemetry Stream ({telemetry.length})</SectionTitle>
            {telemetry.length === 0 ? (
              <EmptyState title="No telemetry ingested yet" />
            ) : (
              <div className="space-y-2 text-xs max-h-72 overflow-y-auto">
                {telemetry.map((t: any) => (
                  <div key={t.id} className="p-2.5 rounded-lg border border-[var(--border)] flex items-center justify-between gap-2">
                    <div>
                      <div className="font-medium text-[var(--text-primary)]">
                        {t.device_uid} · {t.temperature_c ?? "—"}°C · {t.humidity_pct ?? "—"}% RH
                        {t.is_simulated && " (Simulated)"}
                      </div>
                      {t.excursion_reason && (
                        <div className="text-[var(--status-fail-text)]">{t.excursion_reason}</div>
                      )}
                    </div>
                    <StatusBadge status={t.excursion_flag ? "high" : "pass"} label={t.excursion_flag ? "Excursion" : "Normal"} />
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle>Cargo &amp; Cold-Chain Incidents ({incidents.length})</SectionTitle>
            {incidents.length === 0 ? (
              <EmptyState title="No cargo incidents reported" />
            ) : (
              <div className="space-y-2.5 text-xs max-h-72 overflow-y-auto">
                {incidents.map((inc: any) => (
                  <div key={inc.id} className="p-3 rounded-lg border border-[var(--border)] space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--text-primary)]">
                        <Link href={`/shipments/${inc.shipment_id}`} className="text-[var(--accent-text)] hover:underline">
                          {inc.shipment_reference}
                        </Link>{" "}
                        · {inc.incident_type.replace(/_/g, " ")}
                      </span>
                      <StatusBadge status={inc.status} />
                    </div>
                    <div className="text-[var(--text-secondary)]">{inc.description}</div>
                    {inc.status !== "resolved" && (
                      <Button size="sm" variant="secondary" onClick={() => resolveIncMut.mutate(inc.id)}>
                        <CheckCircle2 className="w-3 h-3" />
                        Resolve Incident
                      </Button>
                    )}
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
