"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Download } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { RiskBadge, StatusBadge } from "@/components/ui/StatusBadge";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch, downloadAuthorizedFile } from "@/lib/api";

interface Shipment {
  id: string;
  reference_number: string;
  direction: string;
  customer_name: string | null;
  exporter_name: string;
  importer_name: string;
  origin_country: string | null;
  destination_country: string | null;
  transport_mode: string;
  expected_delivery_date: string | null;
  operational_status: string;
  risk_score_cached: number | null;
  status: string;
  updated_at: string;
}

export default function ShipmentsPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [opStatusFilter, setOpStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkOpStatus, setBulkOpStatus] = useState("in_transit");

  const { data, isLoading } = useQuery({
    queryKey: ["shipments", search, statusFilter, opStatusFilter, page],
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: "15" });
      if (search) params.set("search", search);
      if (statusFilter) params.set("status", statusFilter);
      if (opStatusFilter) params.set("operational_status", opStatusFilter);
      return apiFetch<{ items: Shipment[]; total: number; page: number; page_size: number }>(
        `/shipments?${params.toString()}`
      );
    },
  });

  const bulkMut = useMutation({
    mutationFn: (payload: {
      shipment_ids: string[];
      action: "archive" | "update_operational_status";
      operational_status?: string;
    }) =>
      apiFetch("/shipments/bulk", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setSelectedIds([]);
      qc.invalidateQueries({ queryKey: ["shipments"] });
    },
  });

  const toggleSelectAll = () => {
    if (!data?.items.length) return;
    if (selectedIds.length === data.items.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(data.items.map((s) => s.id));
    }
  };

  const toggleSelectOne = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Shipments"
          description="Manage import/export shipments across the complete lifecycle from booking and document verification to delivery and closure."
          actions={
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  downloadAuthorizedFile("/shipments/export", "auditflow-shipments.csv")
                }
              >
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
                Export CSV
              </Button>
              <Link
                href="/shipments/new"
                className="inline-flex items-center justify-center px-4 py-2 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-[var(--accent-fg)] text-sm font-medium transition-colors"
              >
                + Create Shipment
              </Link>
            </div>
          }
        />

        <div className="flex flex-wrap gap-3">
          <div className="w-full sm:w-72">
            <label htmlFor="shipment-search" className="sr-only">
              Search shipments
            </label>
            <input
              id="shipment-search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search reference, customer, origin, destination..."
              className={INPUT_CLASSES}
            />
          </div>
          <select
            id="shipment-op-filter"
            aria-label="Filter by operational status"
            value={opStatusFilter}
            onChange={(e) => {
              setOpStatusFilter(e.target.value);
              setPage(1);
            }}
            className={SELECT_CLASSES}
          >
            <option value="">All lifecycle stages</option>
            <option value="draft">Draft</option>
            <option value="booked">Booked</option>
            <option value="in_transit">In Transit</option>
            <option value="at_warehouse">At Warehouse</option>
            <option value="delayed">Delayed</option>
            <option value="delivered">Delivered</option>
            <option value="closed">Closed</option>
            <option value="exception">Exception</option>
          </select>
          <select
            id="shipment-status-filter"
            aria-label="Filter shipments by verification status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className={SELECT_CLASSES}
          >
            <option value="">All verification states</option>
            <option value="draft">Draft</option>
            <option value="documents_uploaded">Documents Uploaded</option>
            <option value="pending_review">Pending Review</option>
            <option value="verified_passed">Verified Passed</option>
            <option value="verified_failed">Verified Failed</option>
            <option value="needs_correction">Needs Correction</option>
            <option value="approved_internal">Approved Internal</option>
          </select>
        </div>

        {selectedIds.length > 0 && (
          <SurfaceCard className="flex flex-wrap items-center justify-between gap-3 py-2.5 bg-[var(--brand-primary-soft)]/50 border-[var(--accent-subtle-border)]">
            <span className="text-xs font-semibold text-[var(--text-primary)]">
              {selectedIds.length} shipment(s) selected
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Bulk lifecycle status"
                value={bulkOpStatus}
                onChange={(e) => setBulkOpStatus(e.target.value)}
                className={SELECT_CLASSES}
              >
                <option value="booked">Booked</option>
                <option value="in_transit">In Transit</option>
                <option value="at_warehouse">At Warehouse</option>
                <option value="delayed">Delayed</option>
                <option value="delivered">Delivered</option>
                <option value="closed">Closed</option>
              </select>
              <Button
                variant="secondary"
                size="sm"
                disabled={bulkMut.isPending}
                onClick={() =>
                  bulkMut.mutate({
                    shipment_ids: selectedIds,
                    action: "update_operational_status",
                    operational_status: bulkOpStatus,
                  })
                }
              >
                Apply Stage
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={bulkMut.isPending}
                onClick={() =>
                  bulkMut.mutate({ shipment_ids: selectedIds, action: "archive" })
                }
              >
                <Archive className="w-3.5 h-3.5" aria-hidden="true" />
                Archive Selected
              </Button>
            </div>
          </SurfaceCard>
        )}

        <SurfaceCard padded={false} className="overflow-hidden">
          {isLoading ? (
            <div className="p-8 text-sm text-[var(--text-muted)]">Loading shipments...</div>
          ) : !data || data.items.length === 0 ? (
            <EmptyState
              title="No shipments found"
              description="No shipments match your current search or status filters."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-[var(--bg-surface-secondary)] text-xs font-medium text-[var(--text-secondary)] text-left border-b border-[var(--border)]">
                    <tr>
                      <th className="px-4 py-3 w-8">
                        <input
                          type="checkbox"
                          aria-label="Select all visible shipments"
                          checked={!!data?.items.length && selectedIds.length === data.items.length}
                          onChange={toggleSelectAll}
                        />
                      </th>
                      <th className="px-4 py-3">Reference</th>
                      <th className="px-4 py-3">Customer</th>
                      <th className="px-4 py-3">Route</th>
                      <th className="px-4 py-3">Mode</th>
                      <th className="px-4 py-3">Lifecycle</th>
                      <th className="px-4 py-3">ETA</th>
                      <th className="px-4 py-3">Risk</th>
                      <th className="px-4 py-3">Verification</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {data.items.map((s) => (
                      <tr
                        key={s.id}
                        className="hover:bg-[var(--bg-surface-secondary)]/60 transition-colors"
                      >
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            aria-label={`Select ${s.reference_number}`}
                            checked={selectedIds.includes(s.id)}
                            onChange={() => toggleSelectOne(s.id)}
                          />
                        </td>
                        <td className="px-4 py-3 font-semibold whitespace-nowrap">
                          <Link
                            href={`/shipments/${s.id}`}
                            className="text-[var(--accent-text)] hover:underline"
                          >
                            {s.reference_number}
                          </Link>
                        </td>
                        <td className="px-4 py-3 text-[var(--text-primary)]">
                          {s.customer_name || s.importer_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-[var(--text-secondary)]">
                          {s.origin_country || "—"} → {s.destination_country || "—"}
                        </td>
                        <td className="px-4 py-3 uppercase text-xs text-[var(--text-muted)]">
                          {s.transport_mode}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={s.operational_status || "draft"} />
                        </td>
                        <td className="px-4 py-3 text-xs text-[var(--text-secondary)] tabular-nums whitespace-nowrap">
                          {s.expected_delivery_date || "—"}
                        </td>
                        <td className="px-4 py-3">
                          <RiskBadge score={s.risk_score_cached} />
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={s.status} />
                        </td>
                        <td className="px-4 py-3 text-right space-x-3 whitespace-nowrap">
                          <Link
                            href={`/shipments/${s.id}`}
                            className="text-xs font-medium text-[var(--accent-text)] hover:underline"
                          >
                            Open
                          </Link>
                          <Link
                            href={`/shipments/${s.id}/compare`}
                            className="text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:underline"
                          >
                            Compare
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="px-4 py-3 border-t border-[var(--border)] flex items-center justify-between text-xs text-[var(--text-muted)]">
                <span>
                  Page {page} of {totalPages} ({data.total} total)
                </span>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </SurfaceCard>
      </div>
    </AppShell>
  );
}
