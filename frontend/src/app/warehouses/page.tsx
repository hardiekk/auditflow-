"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Clock, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch } from "@/lib/api";

export default function WarehousesPage() {
  const qc = useQueryClient();
  const [facName, setFacName] = useState("");
  const [facCode, setFacCode] = useState("");
  const [facType, setFacType] = useState("warehouse");

  const [dsFac, setDsFac] = useState("");
  const [dsShip, setDsShip] = useState("");
  const [dsDock, setDsDock] = useState("DOCK-A1");
  const [dsWait, setDsWait] = useState("30");
  const [dsCause, setDsCause] = useState("");

  const { data: facilities = [] } = useQuery({
    queryKey: ["facilities"],
    queryFn: () => apiFetch<any[]>("/facilities"),
  });
  const { data: sessions = [] } = useQuery({
    queryKey: ["dock-sessions"],
    queryFn: () => apiFetch<any[]>("/dock-sessions"),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["wh-shipments"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const addFacMut = useMutation({
    mutationFn: () =>
      apiFetch("/facilities", {
        method: "POST",
        body: JSON.stringify({ name: facName, code: facCode, facility_type: facType }),
      }),
    onSuccess: () => {
      setFacName("");
      setFacCode("");
      qc.invalidateQueries({ queryKey: ["facilities"] });
    },
  });

  const addDockMut = useMutation({
    mutationFn: () =>
      apiFetch("/dock-sessions", {
        method: "POST",
        body: JSON.stringify({
          facility_id: dsFac || facilities[0]?.id,
          shipment_id: dsShip || shipmentsData?.items?.[0]?.id,
          dock_code: dsDock,
          waiting_minutes: Number(dsWait) || 0,
          delay_cause: dsCause || null,
          status: "docked",
        }),
      }),
    onSuccess: () => {
      setDsCause("");
      qc.invalidateQueries({ queryKey: ["dock-sessions"] });
    },
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Warehouse Intelligence & Dock Operations"
          description="Manage warehouse facilities, automatic geofences, gate-in/gate-out dock sessions, and waiting-time SLAs."
        />

        <div className="grid lg:grid-cols-3 gap-6">
          <SurfaceCard className="space-y-4">
            <SectionTitle>Register Facility</SectionTitle>
            <div className="space-y-2.5 text-xs">
              <input
                value={facName}
                onChange={(e) => setFacName(e.target.value)}
                placeholder="Facility name (e.g. Pune ICD Hub)"
                className={INPUT_CLASSES}
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  value={facCode}
                  onChange={(e) => setFacCode(e.target.value)}
                  placeholder="Code (PUNE-WH)"
                  className={INPUT_CLASSES}
                />
                <select
                  aria-label="Facility type"
                  value={facType}
                  onChange={(e) => setFacType(e.target.value)}
                  className={SELECT_CLASSES}
                >
                  <option value="warehouse">Warehouse</option>
                  <option value="port">Port Terminal</option>
                  <option value="airport">Air Cargo Hub</option>
                  <option value="customer_site">Customer Site</option>
                </select>
              </div>
              <Button size="sm" disabled={!facName || !facCode} onClick={() => addFacMut.mutate()}>
                <Building2 className="w-3.5 h-3.5" /> Add Facility
              </Button>
            </div>

            <div className="pt-3 border-t border-[var(--border)] space-y-2 text-xs">
              <div className="font-semibold text-[var(--text-secondary)]">
                Active Facilities ({facilities.length})
              </div>
              {facilities.map((f) => (
                <div key={f.id} className="p-2.5 rounded-lg border border-[var(--border)] flex justify-between">
                  <div>
                    <div className="font-semibold text-[var(--text-primary)]">{f.name}</div>
                    <div className="text-[var(--text-muted)]">
                      {f.code} · {f.facility_type}
                    </div>
                  </div>
                  <StatusBadge status="ACTIVE" />
                </div>
              ))}
            </div>
          </SurfaceCard>

          <SurfaceCard className="lg:col-span-2 space-y-4">
            <SectionTitle>Dock Sessions &amp; Gate Waiting Time ({sessions.length})</SectionTitle>
            {facilities.length > 0 && (shipmentsData?.items?.length || 0) > 0 && (
              <div className="grid sm:grid-cols-5 gap-2 p-3 rounded-xl bg-[var(--bg-surface-secondary)] border border-[var(--border)] text-xs">
                <select
                  aria-label="Dock session facility"
                  value={dsFac || facilities[0]?.id}
                  onChange={(e) => setDsFac(e.target.value)}
                  className={SELECT_CLASSES}
                >
                  {facilities.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Dock session shipment"
                  value={dsShip || shipmentsData?.items?.[0]?.id}
                  onChange={(e) => setDsShip(e.target.value)}
                  className={SELECT_CLASSES}
                >
                  {(shipmentsData?.items || []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.reference_number}
                    </option>
                  ))}
                </select>
                <input
                  value={dsDock}
                  onChange={(e) => setDsDock(e.target.value)}
                  placeholder="Dock code"
                  className={INPUT_CLASSES}
                />
                <input
                  type="number"
                  value={dsWait}
                  onChange={(e) => setDsWait(e.target.value)}
                  placeholder="Wait min"
                  className={INPUT_CLASSES}
                />
                <Button size="sm" onClick={() => addDockMut.mutate()}>
                  <Plus className="w-3.5 h-3.5" /> Log Dock
                </Button>
              </div>
            )}

            {sessions.length === 0 ? (
              <EmptyState title="No dock sessions recorded yet" />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="bg-[var(--bg-surface-secondary)] text-left border-b border-[var(--border)]">
                    <tr>
                      <th className="px-3 py-2.5">Shipment</th>
                      <th className="px-3 py-2.5">Facility</th>
                      <th className="px-3 py-2.5">Dock</th>
                      <th className="px-3 py-2.5">Waiting</th>
                      <th className="px-3 py-2.5">Delay Cause</th>
                      <th className="px-3 py-2.5">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {sessions.map((s) => (
                      <tr key={s.id}>
                        <td className="px-3 py-2.5 font-semibold text-[var(--accent-text)]">
                          {s.shipment_reference}
                        </td>
                        <td className="px-3 py-2.5">{s.facility_name}</td>
                        <td className="px-3 py-2.5 font-mono">{s.dock_code}</td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`inline-flex items-center gap-1 font-medium ${
                              s.waiting_minutes > 45
                                ? "text-[var(--status-fail-text)]"
                                : "text-[var(--text-primary)]"
                            }`}
                          >
                            <Clock className="w-3 h-3" /> {s.waiting_minutes}m
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-[var(--text-muted)]">{s.delay_cause || "—"}</td>
                        <td className="px-3 py-2.5">
                          <StatusBadge status={s.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SurfaceCard>
        </div>
      </div>
    </AppShell>
  );
}

