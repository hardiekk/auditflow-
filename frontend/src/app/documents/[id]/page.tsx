"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Download, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch, downloadAuthorizedFile } from "@/lib/api";

export default function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [editingFieldId, setEditingFieldId] = useState<string | null>(null);
  const [editVal, setEditVal] = useState("");

  const { data: doc, isLoading } = useQuery({
    queryKey: ["document-detail", id],
    queryFn: () => apiFetch<any>(`/documents/${id}`),
  });

  const overrideTypeMut = useMutation({
    mutationFn: (document_type: string) =>
      apiFetch(`/documents/${id}/classify`, {
        method: "PATCH",
        body: JSON.stringify({ document_type }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["document-detail", id] }),
  });

  const updateFieldMut = useMutation({
    mutationFn: ({ fieldId, raw_value }: { fieldId: string; raw_value: string }) =>
      apiFetch(`/extracted-fields/${fieldId}`, {
        method: "PATCH",
        body: JSON.stringify({ raw_value, review_status: "confirmed" }),
      }),
    onSuccess: () => {
      setEditingFieldId(null);
      qc.invalidateQueries({ queryKey: ["document-detail", id] });
    },
  });

  const retryMut = useMutation({
    mutationFn: () => apiFetch(`/documents/${id}/retry`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["document-detail", id] }),
  });

  const currentVer = doc?.versions?.find((v: any) => v.is_current);

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title={currentVer?.original_filename || "Document Detail"}
          description={
            doc
              ? `${doc.document_type.replace(/_/g, " ")} · Shipment ${doc.shipment_reference || doc.shipment_id}`
              : "Loading document metadata..."
          }
          breadcrumbs={[
            { label: "Document Intelligence", href: "/documents" },
            { label: currentVer?.original_filename || "Detail" },
          ]}
          actions={
            doc &&
            currentVer && (
              <div className="flex flex-wrap gap-2">
                <Link
                  href={`/shipments/${doc.shipment_id}`}
                  className="px-3.5 py-2 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-secondary)]"
                >
                  Open Shipment
                </Link>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={retryMut.isPending}
                  onClick={() => retryMut.mutate()}
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${retryMut.isPending ? "animate-spin" : ""}`} />
                  {retryMut.isPending ? "Retrying..." : "Retry Extraction"}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    downloadAuthorizedFile(
                      `/document-versions/${currentVer.id}/download`,
                      currentVer.original_filename
                    )
                  }
                >
                  <Download className="w-3.5 h-3.5" />
                  Download Original
                </Button>
              </div>
            )
          }
        />

        {isLoading || !doc ? (
          <div className="text-sm text-[var(--text-muted)]">Loading document...</div>
        ) : (
          <>
            <SurfaceCard className="grid sm:grid-cols-4 gap-4 text-xs">
              <div>
                <div className="text-[var(--text-muted)]">Classification</div>
                <select
                  aria-label="Override document type"
                  value={doc.document_type}
                  onChange={(e) => overrideTypeMut.mutate(e.target.value)}
                  className={`${SELECT_CLASSES} mt-1 w-full text-xs`}
                >
                  <option value="commercial_invoice">Commercial Invoice</option>
                  <option value="packing_list">Packing List</option>
                  <option value="bill_of_lading">Bill of Lading</option>
                  <option value="certificate_of_origin">Certificate of Origin</option>
                  <option value="air_waybill">Air Waybill</option>
                  <option value="freight_invoice">Freight Invoice</option>
                  <option value="delivery_challan">Delivery Challan</option>
                  <option value="eway_bill">E-Way Bill</option>
                  <option value="lorry_receipt">Lorry Receipt</option>
                  <option value="other_certificate">Other Certificate</option>
                  <option value="unknown">Unknown</option>
                </select>
              </div>
              <div>
                <div className="text-[var(--text-muted)]">Confidence</div>
                <div className="font-semibold text-sm text-[var(--text-primary)] mt-1">
                  {doc.classification_confidence !== null
                    ? `${Math.round(doc.classification_confidence * 100)}% (${doc.classification_uncertainty})`
                    : "Manual"}
                </div>
              </div>
              <div>
                <div className="text-[var(--text-muted)]">Status</div>
                <div className="mt-1">
                  <StatusBadge status={doc.processing_status} />
                </div>
              </div>
              <div>
                <div className="text-[var(--text-muted)]">Versions</div>
                <div className="font-semibold text-sm text-[var(--text-primary)] mt-1">
                  v{doc.current_version_number} ({doc.versions.length} total)
                </div>
              </div>
            </SurfaceCard>

            <div className="grid lg:grid-cols-2 gap-6">
              <SurfaceCard>
                <SectionTitle>Extracted Page Text ({doc.pages.length} pages)</SectionTitle>
                {doc.pages.length === 0 ? (
                  <EmptyState title="No extracted page text" />
                ) : (
                  <div className="space-y-3 max-h-[520px] overflow-y-auto">
                    {doc.pages.map((p: any) => (
                      <div
                        key={p.page_number}
                        className="p-3 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)] text-xs font-mono whitespace-pre-wrap"
                      >
                        <div className="text-[11px] font-sans font-semibold text-[var(--text-muted)] mb-1.5">
                          Page {p.page_number} · Source: {p.extraction_source}
                        </div>
                        {p.raw_text || "(Empty page)"}
                      </div>
                    ))}
                  </div>
                )}
              </SurfaceCard>

              <SurfaceCard>
                <SectionTitle>Structured Fields &amp; Evidence ({doc.fields.length})</SectionTitle>
                {doc.fields.length === 0 ? (
                  <EmptyState title="No structured fields extracted" />
                ) : (
                  <div className="space-y-2.5 max-h-[520px] overflow-y-auto">
                    {doc.fields.map((f: any) => (
                      <div
                        key={f.id}
                        className="p-3 rounded-lg border border-[var(--border)] space-y-1.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[var(--text-primary)]">
                            {f.field_name}
                          </span>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={f.review_status} showIcon={false} />
                            <button
                              type="button"
                              onClick={() => {
                                setEditingFieldId(f.id);
                                setEditVal(f.raw_value || "");
                              }}
                              className="text-[var(--accent-text)] hover:underline cursor-pointer"
                            >
                              Correct
                            </button>
                          </div>
                        </div>

                        {editingFieldId === f.id ? (
                          <div className="flex items-center gap-2 pt-1">
                            <input
                              value={editVal}
                              onChange={(e) => setEditVal(e.target.value)}
                              className={`${INPUT_CLASSES} py-1 text-xs`}
                            />
                            <Button
                              size="sm"
                              onClick={() =>
                                updateFieldMut.mutate({ fieldId: f.id, raw_value: editVal })
                              }
                            >
                              <Check className="w-3.5 h-3.5" /> Save
                            </Button>
                          </div>
                        ) : (
                          <div className="text-[var(--text-secondary)]">
                            Raw: <span className="font-medium">{f.raw_value || "—"}</span> ·
                            Normalized:{" "}
                            <span className="font-mono text-[var(--text-primary)]">
                              {f.normalized_value || "—"} {f.unit || ""}
                            </span>
                          </div>
                        )}

                        {f.supporting_text && (
                          <div className="text-[11px] text-[var(--text-muted)] bg-[var(--bg-surface-secondary)] px-2 py-1 rounded">
                            p.{f.source_page || 1}: {f.supporting_text}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </SurfaceCard>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}

