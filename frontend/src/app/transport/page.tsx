"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Plus, ShieldAlert, Truck, UserCheck, X } from "lucide-react";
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
import { useAuth } from "@/lib/auth";

export default function TransportFleetPage() {
  const { user } = useAuth();
  const qc = useQueryClient();

  const [trName, setTrName] = useState("");
  const [trCode, setTrCode] = useState("");
  const [vehReg, setVehReg] = useState("");
  const [vehType, setVehType] = useState("truck");
  const [vehCarrier, setVehCarrier] = useState("");
  const [drvName, setDrvName] = useState("");
  const [drvCarrier, setDrvCarrier] = useState("");

  const { data: transporters = [] } = useQuery({
    queryKey: ["transporters"],
    queryFn: () => apiFetch<any[]>("/transporters"),
  });
  const { data: vehicles = [] } = useQuery({
    queryKey: ["vehicles"],
    queryFn: () => apiFetch<any[]>("/vehicles"),
  });
  const { data: drivers = [] } = useQuery({
    queryKey: ["drivers"],
    queryFn: () => apiFetch<any[]>("/drivers"),
  });
  const { data: subcontracts = [] } = useQuery({
    queryKey: ["subcontracts"],
    queryFn: () => apiFetch<any[]>("/subcontracts"),
  });

  const addTrMut = useMutation({
    mutationFn: () =>
      apiFetch("/transporters", {
        method: "POST",
        body: JSON.stringify({ name: trName, code: trCode, mode_capabilities: ["road"] }),
      }),
    onSuccess: () => {
      setTrName("");
      setTrCode("");
      qc.invalidateQueries({ queryKey: ["transporters"] });
    },
  });

  const addVehMut = useMutation({
    mutationFn: () =>
      apiFetch("/vehicles", {
        method: "POST",
        body: JSON.stringify({
          registration_no: vehReg,
          vehicle_type: vehType,
          transporter_id: vehCarrier || null,
        }),
      }),
    onSuccess: () => {
      setVehReg("");
      qc.invalidateQueries({ queryKey: ["vehicles"] });
    },
  });

  const addDrvMut = useMutation({
    mutationFn: () =>
      apiFetch("/drivers", {
        method: "POST",
        body: JSON.stringify({
          full_name: drvName,
          transporter_id: drvCarrier || null,
        }),
      }),
    onSuccess: () => {
      setDrvName("");
      qc.invalidateQueries({ queryKey: ["drivers"] });
    },
  });

  const reviewSubMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "approved" | "rejected" }) =>
      apiFetch(`/subcontracts/${id}/approve`, {
        method: "PATCH",
        body: JSON.stringify({ approval_status: status }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["subcontracts"] }),
  });

  const canReviewSub = user?.role === "org_admin" || user?.role === "compliance_reviewer";

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Transport, Fleet & Subcontracting Transparency"
          description="Manage transporters, vehicles, drivers, and detect or authorize subcontracted carrier assignments."
        />

        {/* Subcontracting Transparency Panel */}
        <SurfaceCard>
          <SectionTitle
            subtitle="Detects carrier reassignments requiring formal authorization"
            right={
              <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--status-review-text)]">
                <ShieldAlert className="w-4 h-4" />
                {subcontracts.filter((s) => s.unauthorized_flag).length} Unapproved
              </span>
            }
          >
            Subcontracting Transparency Engine
          </SectionTitle>

          {subcontracts.length === 0 ? (
            <EmptyState title="No subcontracting handoffs recorded" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-[var(--bg-surface-secondary)] text-left border-b border-[var(--border)]">
                  <tr>
                    <th className="px-3 py-2.5">Shipment</th>
                    <th className="px-3 py-2.5">Primary Carrier</th>
                    <th className="px-3 py-2.5">Subcontracted Carrier</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Notes</th>
                    {canReviewSub && <th className="px-3 py-2.5 text-right">Action</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {subcontracts.map((s) => (
                    <tr key={s.id}>
                      <td className="px-3 py-2.5 font-semibold">
                        <Link
                          href={`/shipments/${s.shipment_id}`}
                          className="text-[var(--accent-text)] hover:underline"
                        >
                          {s.shipment_reference}
                        </Link>
                      </td>
                      <td className="px-3 py-2.5">{s.primary_transporter_name}</td>
                      <td className="px-3 py-2.5 font-medium">{s.subcontracted_transporter_name}</td>
                      <td className="px-3 py-2.5">
                        <StatusBadge
                          status={s.unauthorized_flag ? "DELAYED" : "PASS"}
                          label={s.unauthorized_flag ? `Unauthorized (${s.approval_status})` : "Approved"}
                        />
                      </td>
                      <td className="px-3 py-2.5 text-[var(--text-muted)]">{s.notes || "—"}</td>
                      {canReviewSub && (
                        <td className="px-3 py-2.5 text-right space-x-1.5">
                          <Button
                            size="sm"
                            variant="success"
                            onClick={() => reviewSubMut.mutate({ id: s.id, status: "approved" })}
                          >
                            <Check className="w-3 h-3" /> Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => reviewSubMut.mutate({ id: s.id, status: "rejected" })}
                          >
                            <X className="w-3 h-3" /> Reject
                          </Button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SurfaceCard>

        {/* Fleet Master Data */}
        <div className="grid lg:grid-cols-3 gap-6">
          <SurfaceCard className="space-y-4">
            <SectionTitle>Transporters ({transporters.length})</SectionTitle>
            <div className="flex gap-2">
              <input
                value={trName}
                onChange={(e) => setTrName(e.target.value)}
                placeholder="Carrier name"
                className={`${INPUT_CLASSES} text-xs`}
              />
              <input
                value={trCode}
                onChange={(e) => setTrCode(e.target.value)}
                placeholder="Code"
                className={`${INPUT_CLASSES} text-xs w-24`}
              />
              <Button
                size="sm"
                disabled={!trName || !trCode}
                onClick={() => addTrMut.mutate()}
                aria-label="Add transporter"
              >
                <Plus className="w-4 h-4" />
              </Button>
            </div>
            <div className="space-y-2 text-xs">
              {transporters.map((t) => (
                <div key={t.id} className="p-2.5 rounded-lg border border-[var(--border)] flex justify-between">
                  <div>
                    <div className="font-semibold text-[var(--text-primary)]">{t.name}</div>
                    <div className="text-[var(--text-muted)]">{t.code}</div>
                  </div>
                  <StatusBadge status="ACTIVE" />
                </div>
              ))}
            </div>
          </SurfaceCard>

          <SurfaceCard className="space-y-4">
            <SectionTitle>Vehicles ({vehicles.length})</SectionTitle>
            <div className="space-y-2">
              <div className="flex gap-2">
                <input
                  value={vehReg}
                  onChange={(e) => setVehReg(e.target.value)}
                  placeholder="Reg No (MH-04-XX-1234)"
                  className={`${INPUT_CLASSES} text-xs`}
                />
                <select
                  aria-label="Vehicle type"
                  value={vehType}
                  onChange={(e) => setVehType(e.target.value)}
                  className={`${SELECT_CLASSES} text-xs`}
                >
                  <option value="truck">Truck</option>
                  <option value="container_trailer">Trailer</option>
                  <option value="van">Van</option>
                </select>
              </div>
              <div className="flex gap-2">
                <select
                  aria-label="Vehicle transporter"
                  value={vehCarrier}
                  onChange={(e) => setVehCarrier(e.target.value)}
                  className={`${SELECT_CLASSES} text-xs flex-1`}
                >
                  <option value="">Assign transporter...</option>
                  {transporters.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
                <Button size="sm" disabled={!vehReg} onClick={() => addVehMut.mutate()}>
                  <Truck className="w-3.5 h-3.5" /> Add
                </Button>
              </div>
            </div>
            <div className="space-y-2 text-xs">
              {vehicles.map((v) => (
                <div key={v.id} className="p-2.5 rounded-lg border border-[var(--border)] flex justify-between">
                  <div>
                    <div className="font-mono font-semibold text-[var(--text-primary)]">
                      {v.registration_no}
                    </div>
                    <div className="text-[var(--text-muted)]">
                      {v.vehicle_type} · {v.transporter_name || "Unassigned"}
                    </div>
                  </div>
                  <StatusBadge status="ACTIVE" />
                </div>
              ))}
            </div>
          </SurfaceCard>

          <SurfaceCard className="space-y-4">
            <SectionTitle>Drivers ({drivers.length})</SectionTitle>
            <div className="space-y-2">
              <input
                value={drvName}
                onChange={(e) => setDrvName(e.target.value)}
                placeholder="Driver full name"
                className={`${INPUT_CLASSES} text-xs`}
              />
              <div className="flex gap-2">
                <select
                  aria-label="Driver transporter"
                  value={drvCarrier}
                  onChange={(e) => setDrvCarrier(e.target.value)}
                  className={`${SELECT_CLASSES} text-xs flex-1`}
                >
                  <option value="">Assign transporter...</option>
                  {transporters.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
                <Button size="sm" disabled={!drvName} onClick={() => addDrvMut.mutate()}>
                  <UserCheck className="w-3.5 h-3.5" /> Add
                </Button>
              </div>
            </div>
            <div className="space-y-2 text-xs">
              {drivers.map((d) => (
                <div key={d.id} className="p-2.5 rounded-lg border border-[var(--border)] flex justify-between">
                  <div>
                    <div className="font-semibold text-[var(--text-primary)]">{d.full_name}</div>
                    <div className="text-[var(--text-muted)]">{d.transporter_name || "Unassigned"}</div>
                  </div>
                  <StatusBadge status="ACTIVE" />
                </div>
              ))}
            </div>
          </SurfaceCard>
        </div>
      </div>
    </AppShell>
  );
}

