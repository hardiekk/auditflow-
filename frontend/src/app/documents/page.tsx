"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { FileSearch } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function DocumentsHubPage() {
  const [search, setSearch] = useState("");
  const [docType, setDocType] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["documents-hub", search, docType, statusFilter, page],
    queryFn: () => {
      const p = new URLSearchParams({ page: String(page), page_size: "15" });
      if (search) p.set("search", search);
      if (docType) p.set("document_type", docType);
      if (statusFilter) p.set("processing_status", statusFilter);
      return apiFetch<{ items: any[]; total: number; page: number; page_size: number }>(
        `/documents?${p.toString()}`
      );
    },
  });

  const items = data?.items || [];
  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Document Intelligence"
          description="Inspect classified trade & transport documents, OCR extraction methods, confidence, and source evidence."
        />

        <div className="flex flex-wrap gap-3">
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search by shipment reference or type..."
            aria-label="Search documents"
            className={`${INPUT_CLASSES} sm:w-72`}
          />
          <select
            value={docType}
            onChange={(e) => {
              setDocType(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by document type"
            className={SELECT_CLASSES}
          >
            <option value="">All document types</option>
            <option value="commercial_invoice">Commercial Invoice</option>
            <option value="packing_list">Packing List</option>
            <option value="bill_of_lading">Bill of Lading</option>
            <option value="certificate_of_origin">Certificate of Origin</option>
            <option value="air_waybill">Air Waybill</option>
            <option value="freight_invoice">Freight Invoice</option>
            <option value="delivery_challan">Delivery Challan</option>
            <option value="eway_bill">E-Way Bill</option>
            <option value="lorry_receipt">Lorry Receipt</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by processing status"
            className={SELECT_CLASSES}
          >
            <option value="">All extraction statuses</option>
            <option value="completed">Completed</option>
            <option value="needs_review">Needs Review</option>
            <option value="extracting">Extracting</option>
            <option value="failed">Failed</option>
          </select>
        </div>

        <SurfaceCard padded={false} className="overflow-hidden">
          {isLoading ? (
            <div className="p-8 text-sm text-[var(--text-muted)]">Loading documents...</div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={<FileSearch className="w-7 h-7" />}
              title="No documents uploaded yet"
              description="Open a shipment to upload Commercial Invoices, Packing Lists, Bills of Lading, or Freight Invoices."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)] text-left border-b border-[var(--border)]">
                    <tr>
                      <th className="px-4 py-3">Filename</th>
                      <th className="px-4 py-3">Document Type</th>
                      <th className="px-4 py-3">Shipment</th>
                      <th className="px-4 py-3">Version</th>
                      <th className="px-4 py-3">Extraction</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {items.map((d) => (
                      <tr
                        key={d.id}
                        className="hover:bg-[var(--bg-surface-secondary)]/60 transition-colors"
                      >
                        <td className="px-4 py-3 font-medium text-[var(--text-primary)]">
                          <Link
                            href={`/documents/${d.id}`}
                            className="text-[var(--accent-text)] hover:underline"
                          >
                            {d.current_version?.original_filename || "Document"}
                          </Link>
                        </td>
                        <td className="px-4 py-3 capitalize text-[var(--text-secondary)]">
                          {d.document_type.replace(/_/g, " ")}
                        </td>
                        <td className="px-4 py-3">
                          <Link
                            href={`/shipments/${d.shipment_id}`}
                            className="text-[var(--accent-text)] hover:underline font-medium"
                          >
                            {d.shipment_reference}
                          </Link>
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            status={`v${d.current_version_number}`}
                            tone="neutral"
                            showIcon={false}
                          />
                        </td>
                        <td className="px-4 py-3 text-[var(--text-muted)]">
                          {d.current_version?.extraction_method || "—"} (
                          {d.current_version?.page_count ?? 0}p)
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={d.processing_status} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Link
                            href={`/documents/${d.id}`}
                            className="font-medium text-[var(--accent-text)] hover:underline"
                          >
                            Inspect Fields
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="px-4 py-3 border-t border-[var(--border)] flex items-center justify-between text-xs text-[var(--text-muted)]">
                <span>
                  Page {page} of {totalPages}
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

