"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Download,
  FileUp,
  Play,
  Plus,
  SplitSquareHorizontal,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ActivityTimeline, ShipmentProgress } from "@/components/ui/ActivityTimeline";
import { AlertBanner, RiskBadge, StatusBadge } from "@/components/ui/StatusBadge";
import {
  Breadcrumbs,
  Button,
  EmptyState,
  INPUT_CLASSES,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch, downloadAuthorizedFile } from "@/lib/api";

interface DocumentVersion {
  id: string;
  version_number: number;
  original_filename: string;
  extraction_status: string;
  extraction_method: string | null;
  extraction_error: string | null;
  page_count: number;
  is_current: boolean;
  correction_note: string | null;
}

interface DocumentItem {
  id: string;
  document_type: string;
  predicted_type: string | null;
  classification_confidence: number | null;
  classification_uncertainty: string | null;
  classification_evidence: string | null;
  current_version_number: number;
  processing_status: string;
  versions: DocumentVersion[];
}

interface ExtractedField {
  id: string;
  field_name: string;
  raw_value: string | null;
  normalized_value: string | null;
  unit: string | null;
  source_page: number | null;
  supporting_text: string | null;
  extraction_method: string;
  confidence: number | null;
  review_status: string;
  evidence_verified: boolean;
}

const DOC_TYPES = [
  { value: "unknown", label: "Auto-detect" },
  { value: "commercial_invoice", label: "Commercial Invoice" },
  { value: "packing_list", label: "Packing List" },
  { value: "bill_of_lading", label: "Bill of Lading" },
  { value: "certificate_of_origin", label: "Certificate of Origin" },
  { value: "air_waybill", label: "Air Waybill" },
  { value: "insurance_certificate", label: "Insurance Certificate" },
  { value: "shipping_bill", label: "Shipping Bill" },
  { value: "bill_of_entry", label: "Bill of Entry" },
  { value: "delivery_challan", label: "Delivery Challan" },
  { value: "eway_bill", label: "E-Way Bill" },
  { value: "purchase_order", label: "Purchase Order" },
  { value: "transport_receipt", label: "Transport Receipt" },
  { value: "lorry_receipt", label: "Lorry Receipt" },
  { value: "freight_invoice", label: "Freight Invoice" },
  { value: "inspection_certificate", label: "Inspection Certificate" },
  { value: "other_certificate", label: "Other Certificate" },
];

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "documents", label: "Documents" },
  { id: "verification", label: "Verification" },
  { id: "timeline", label: "Timeline" },
  { id: "custody", label: "Chain of Custody" },
  { id: "transport", label: "Transport" },
  { id: "exceptions", label: "Exceptions" },
  { id: "expenses", label: "Expenses" },
  { id: "financials", label: "Financials" },
  { id: "audit", label: "Activity & Audit Trail" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export default function ShipmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const initialTab = (searchParams.get("tab") as TabId) || "overview";
  const [activeTab, setActiveTab] = useState<TabId>(
    TABS.some((t) => t.id === initialTab) ? initialTab : "overview"
  );

  const qc = useQueryClient();
  const [selectedDocType, setSelectedDocType] = useState("unknown");
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [selectedVersionId, setSelectedVersionId] = useState<string | null>(null);
  const [correctingDocId, setCorrectingDocId] = useState<string | null>(null);
  const [correctionNote, setCorrectionNote] = useState("Corrected discrepancy");

  // Timeline event form state
  const [evTitle, setEvTitle] = useState("");
  const [evLocation, setEvLocation] = useState("");
  const [evOpStatus, setEvOpStatus] = useState("");

  // Custody handover form state
  const [hoSender, setHoSender] = useState("");
  const [hoReceiver, setHoReceiver] = useState("");
  const [hoLocation, setHoLocation] = useState("");
  const [hoCondition, setHoCondition] = useState("good");
  const [hoQtyExp, setHoQtyExp] = useState("");
  const [hoQtyRec, setHoQtyRec] = useState("");
  const [hoAckType, setHoAckType] = useState("digital_ack");
  const [hoAckBy, setHoAckBy] = useState("");

  const { data: shipment } = useQuery({
    queryKey: ["shipment", id],
    queryFn: () => apiFetch<any>(`/shipments/${id}`),
  });

  const { data: documents = [] } = useQuery({
    queryKey: ["shipment-documents", id],
    queryFn: () => apiFetch<DocumentItem[]>(`/shipments/${id}/documents`),
  });

  const { data: runs = [] } = useQuery({
    queryKey: ["shipment-runs", id],
    queryFn: () => apiFetch<any[]>(`/shipments/${id}/verification-runs`),
  });

  const { data: findingsData } = useQuery({
    queryKey: ["shipment-findings", id],
    queryFn: () => apiFetch<{ items: any[] }>(`/findings?shipment_id=${id}`),
  });

  const { data: events = [] } = useQuery({
    queryKey: ["shipment-events", id],
    queryFn: () => apiFetch<any[]>(`/shipments/${id}/events`),
  });

  const { data: custody = [] } = useQuery({
    queryKey: ["shipment-custody", id],
    queryFn: () => apiFetch<any[]>(`/shipments/${id}/custody`),
  });

  const { data: transporters = [] } = useQuery({
    queryKey: ["transporters"],
    queryFn: () => apiFetch<any[]>("/transporters"),
  });

  const { data: shipExpenses = [] } = useQuery({
    queryKey: ["shipment-expenses", id],
    queryFn: () => apiFetch<any[]>(`/freight/expenses?shipment_id=${id}`),
  });

  const { data: shipFreightInvoices = [] } = useQuery({
    queryKey: ["shipment-freight-invoices", id],
    queryFn: () => apiFetch<any[]>(`/freight/invoices?shipment_id=${id}`),
  });

  const { data: shipClosure } = useQuery({
    queryKey: ["shipment-closure", id],
    queryFn: () => apiFetch<any>(`/shipments/${id}/financial-closure`),
  });

  const { data: fields = [] } = useQuery({
    queryKey: ["version-fields", selectedVersionId],
    queryFn: () => apiFetch<ExtractedField[]>(`/document-versions/${selectedVersionId}/fields`),
    enabled: Boolean(selectedVersionId),
  });

  const verifyMut = useMutation({
    mutationFn: () => apiFetch<any>(`/shipments/${id}/verify`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["shipment", id] });
      qc.invalidateQueries({ queryKey: ["shipment-runs", id] });
      qc.invalidateQueries({ queryKey: ["shipment-findings", id] });
      qc.invalidateQueries({ queryKey: ["shipment-events", id] });
    },
  });

  const addEventMut = useMutation({
    mutationFn: () =>
      apiFetch(`/shipments/${id}/events`, {
        method: "POST",
        body: JSON.stringify({
          event_type: "operational_milestone",
          operational_status: evOpStatus || null,
          title: evTitle,
          location_name: evLocation || null,
          source_type: "manual",
        }),
      }),
    onSuccess: () => {
      setEvTitle("");
      setEvLocation("");
      setEvOpStatus("");
      qc.invalidateQueries({ queryKey: ["shipment-events", id] });
      qc.invalidateQueries({ queryKey: ["shipment", id] });
    },
  });

  const addCustodyMut = useMutation({
    mutationFn: () =>
      apiFetch(`/shipments/${id}/custody`, {
        method: "POST",
        body: JSON.stringify({
          sender_name: hoSender,
          sender_role: "shipper",
          receiver_name: hoReceiver,
          receiver_role: "carrier",
          location_name: hoLocation,
          condition_status: hoCondition,
          quantity_expected: hoQtyExp || null,
          quantity_received: hoQtyRec || null,
          unit: "units",
          acknowledgment_type: hoAckType,
          acknowledged_by: hoAckBy || null,
        }),
      }),
    onSuccess: () => {
      setHoSender("");
      setHoReceiver("");
      setHoLocation("");
      setHoQtyExp("");
      setHoQtyRec("");
      setHoAckBy("");
      qc.invalidateQueries({ queryKey: ["shipment-custody", id] });
      qc.invalidateQueries({ queryKey: ["shipment-events", id] });
    },
  });

  const handleFileUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploadError(null);
    for (const file of Array.from(files)) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("document_type", selectedDocType);
      try {
        await apiFetch(`/shipments/${id}/documents?sync_process=true`, {
          method: "POST",
          body: fd,
        });
      } catch (err: any) {
        setUploadError(err?.message || `Failed uploading ${file.name}`);
      }
    }
    qc.invalidateQueries({ queryKey: ["shipment-documents", id] });
    qc.invalidateQueries({ queryKey: ["shipment", id] });
  };

  const handleCorrectedUpload = async (docId: string, file: File | null) => {
    if (!file) return;
    setUploadError(null);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("correction_note", correctionNote);
    try {
      await apiFetch(`/documents/${docId}/versions?reverify=true`, {
        method: "POST",
        body: fd,
      });
      setCorrectingDocId(null);
      qc.invalidateQueries({ queryKey: ["shipment-documents", id] });
      qc.invalidateQueries({ queryKey: ["shipment-runs", id] });
      qc.invalidateQueries({ queryKey: ["shipment-findings", id] });
      qc.invalidateQueries({ queryKey: ["shipment", id] });
    } catch (err: any) {
      setUploadError(err?.message || "Failed uploading corrected version");
    }
  };

  const handleReportDownload = async (format: "pdf" | "csv" | "json") => {
    const rep = await apiFetch<{ download_url: string; id: string }>(
      `/shipments/${id}/reports?format=${format}`,
      { method: "POST" }
    );
    await downloadAuthorizedFile(
      `/reports/${rep.id}/download`,
      `auditflow-${id.slice(0, 8)}.${format}`
    );
  };

  const latestRun = runs[0];
  const findings = findingsData?.items || [];
  const openFindings = findings.filter((f: any) =>
    ["open", "in_review", "reopened"].includes(f.status)
  );
  const transporterName =
    transporters.find((t: any) => t.id === shipment?.transporter_id)?.name ||
    shipment?.transport_mode ||
    "—";

  const renderDocumentSection = () => (
    <div className="space-y-4">
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          handleFileUpload(e.dataTransfer.files);
        }}
        className="p-5 rounded-xl border-2 border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] flex flex-wrap items-center justify-between gap-4"
      >
        <div className="flex items-center gap-3">
          <FileUp className="w-7 h-7 text-[var(--brand-primary)] shrink-0" aria-hidden="true" />
          <div>
            <div className="font-medium text-sm text-[var(--text-primary)]">
              Upload Trade Documents (PDF, PNG, JPEG, TIFF)
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              Drag and drop files here or select files. SHA-256 deduplication and OCR run
              automatically.
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            id="upload-doc-type"
            aria-label="Document type"
            value={selectedDocType}
            onChange={(e) => setSelectedDocType(e.target.value)}
            className={SELECT_CLASSES}
          >
            {DOC_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
          <label className="cursor-pointer inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white text-sm font-medium transition-colors">
            <Upload className="w-4 h-4" aria-hidden="true" />
            <span>Select Files</span>
            <input
              type="file"
              multiple
              aria-label="Select trade documents to upload"
              accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff"
              className="sr-only"
              onChange={(e) => handleFileUpload(e.target.files)}
            />
          </label>
        </div>
      </div>

      {uploadError && <AlertBanner tone="fail">{uploadError}</AlertBanner>}

      <SurfaceCard>
        <SectionTitle>Uploaded Documents ({documents.length})</SectionTitle>
        {documents.length === 0 ? (
          <EmptyState title="No documents uploaded yet" />
        ) : (
          <div className="space-y-3">
            {documents.map((d) => {
              const curr =
                d.versions.find((v) => v.is_current) || d.versions[d.versions.length - 1];
              return (
                <div
                  key={d.id}
                  className="p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/50 flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/documents/${d.id}`}
                        className="font-semibold text-sm text-[var(--accent-text)] hover:underline capitalize"
                      >
                        {d.document_type.replace(/_/g, " ")}
                      </Link>
                      <StatusBadge
                        status={`v${d.current_version_number}`}
                        tone="neutral"
                        showIcon={false}
                      />
                      <StatusBadge status={d.processing_status} />
                    </div>
                    {curr && (
                      <div className="text-xs text-[var(--text-secondary)]">
                        {curr.original_filename} · {curr.page_count} page(s) ·{" "}
                        {curr.extraction_method || "pending"}
                      </div>
                    )}
                    {d.classification_evidence && (
                      <div className="text-xs text-[var(--text-muted)]">
                        {d.classification_evidence}
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/documents/${d.id}`}
                      className="px-3 py-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-secondary)]"
                    >
                      Open Viewer
                    </Link>
                    {curr && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setSelectedVersionId(curr.id)}
                      >
                        Inspect Fields
                      </Button>
                    )}
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        setCorrectingDocId(correctingDocId === d.id ? null : d.id)
                      }
                    >
                      Upload Correction
                    </Button>
                  </div>

                  {correctingDocId === d.id && (
                    <div className="w-full pt-3 border-t border-[var(--border)] flex flex-wrap items-center gap-3">
                      <input
                        value={correctionNote}
                        onChange={(e) => setCorrectionNote(e.target.value)}
                        aria-label="Reason for correction"
                        placeholder="Reason for correction..."
                        className={`${INPUT_CLASSES} flex-1 min-w-[200px]`}
                      />
                      <input
                        type="file"
                        aria-label="Upload corrected document file"
                        accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff"
                        onChange={(e) =>
                          handleCorrectedUpload(d.id, e.target.files?.[0] || null)
                        }
                        className="text-xs text-[var(--text-secondary)]"
                      />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </SurfaceCard>

      {selectedVersionId && (
        <SurfaceCard>
          <SectionTitle
            right={
              <Button variant="ghost" size="sm" onClick={() => setSelectedVersionId(null)}>
                Close
              </Button>
            }
          >
            Extracted Fields (Version {selectedVersionId.slice(0, 8)})
          </SectionTitle>
          {fields.length === 0 ? (
            <EmptyState title="No structured fields extracted for this version" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[var(--border)] text-left text-[var(--text-muted)]">
                    <th className="py-2 pr-3">Field</th>
                    <th className="py-2 pr-3">Raw Value</th>
                    <th className="py-2 pr-3">Normalized</th>
                    <th className="py-2 pr-3">Page</th>
                    <th className="py-2 pr-3">Method</th>
                    <th className="py-2">Evidence Snippet</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {fields.map((f) => (
                    <tr key={f.id}>
                      <td className="py-2 pr-3 font-medium text-[var(--text-primary)]">
                        {f.field_name}
                      </td>
                      <td className="py-2 pr-3 text-[var(--text-secondary)]">
                        {f.raw_value || "—"}
                      </td>
                      <td className="py-2 pr-3 font-mono text-[var(--text-primary)]">
                        {f.normalized_value || "—"} {f.unit || ""}
                      </td>
                      <td className="py-2 pr-3 text-[var(--text-secondary)]">
                        {f.source_page ?? "—"}
                      </td>
                      <td className="py-2 pr-3 text-[var(--text-muted)]">
                        {f.extraction_method}
                      </td>
                      <td className="py-2 text-[var(--text-muted)] max-w-xs truncate">
                        {f.supporting_text || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SurfaceCard>
      )}
    </div>
  );

  const renderVerificationSection = () =>
    latestRun ? (
      <div className="grid lg:grid-cols-2 gap-6">
        <SurfaceCard>
          <SectionTitle
            right={
              <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
                <StatusBadge status={latestRun.overall_result} />
                <span>Score: {latestRun.internal_review_score ?? "N/A"}/100</span>
              </div>
            }
          >
            Rule Results (Run #{latestRun.run_number})
          </SectionTitle>
          <div className="space-y-2.5">
            {latestRun.rule_results.map((rr: any) => (
              <div
                key={rr.rule_code}
                className="p-3 rounded-lg border border-[var(--border)] flex items-start justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium text-[var(--text-primary)]">
                    {rr.rule_code}: {rr.rule_name}
                  </div>
                  <div className="text-xs text-[var(--text-muted)] mt-0.5">{rr.explanation}</div>
                </div>
                <StatusBadge status={rr.status} />
              </div>
            ))}
          </div>
        </SurfaceCard>

        <SurfaceCard>
          <SectionTitle>Discrepancy Findings ({findings.length})</SectionTitle>
          {findings.length === 0 ? (
            <EmptyState title="No discrepancy findings recorded" />
          ) : (
            <div className="space-y-3">
              {findings.map((f: any) => (
                <div
                  key={f.id}
                  className="p-3.5 rounded-lg border border-[var(--border)] space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <StatusBadge
                      status={f.severity}
                      label={`${f.rule_code} · ${f.severity.toUpperCase()}`}
                    />
                    <StatusBadge status={f.status} />
                  </div>
                  <div className="font-medium text-sm text-[var(--text-primary)]">{f.title}</div>
                  <div className="text-xs text-[var(--text-secondary)]">{f.explanation}</div>
                  {(f.absolute_difference || f.relative_difference) && (
                    <div className="text-xs font-mono text-[var(--text-muted)]">
                      Diff: {f.absolute_difference} ({f.relative_difference || "—"})
                    </div>
                  )}
                  <div className="text-xs text-[var(--accent-text)]">{f.suggested_action}</div>
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>
      </div>
    ) : (
      <SurfaceCard>
        <EmptyState
          title="No verification runs executed yet"
          description='Upload documents and click "Run Verification" to execute R1–R10 checks.'
        />
      </SurfaceCard>
    );

  return (
    <AppShell>
      <div className="space-y-5">
        <Breadcrumbs
          items={[
            { label: "Shipments", href: "/shipments" },
            { label: shipment?.reference_number || "Shipment Workspace" },
          ]}
        />

        {/* Workspace Header */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
                {shipment ? shipment.reference_number : "Loading..."}
              </h1>
              {shipment && (
                <>
                  <StatusBadge status={shipment.operational_status || "draft"} />
                  <StatusBadge status={shipment.status} />
                  <RiskBadge score={shipment.risk_score_cached} />
                </>
              )}
            </div>
            {shipment && (
              <p className="text-sm text-[var(--text-muted)]">
                {shipment.customer_name || shipment.importer_name} · {shipment.exporter_name} →{" "}
                {shipment.importer_name} ({shipment.origin_country || "?"} to{" "}
                {shipment.destination_country || "?"})
              </p>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              href={`/shipments/${id}/twin`}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] hover:bg-[var(--bg-surface-secondary)] text-sm font-medium text-[var(--text-primary)] transition-colors"
            >
              Digital Twin
            </Link>
            <Link
              href={`/shipments/${id}/compare`}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] hover:bg-[var(--bg-surface-secondary)] text-sm font-medium text-[var(--text-primary)] transition-colors"
            >
              <SplitSquareHorizontal className="w-4 h-4" aria-hidden="true" />
              Split Compare
            </Link>
            <Button
              onClick={() => verifyMut.mutate()}
              disabled={verifyMut.isPending || documents.length === 0}
            >
              <Play className="w-4 h-4" aria-hidden="true" />
              {verifyMut.isPending ? "Running Rules..." : "Run Verification"}
            </Button>
            <Button variant="secondary" onClick={() => handleReportDownload("pdf")}>
              <Download className="w-4 h-4" aria-hidden="true" /> PDF
            </Button>
            <Button variant="secondary" onClick={() => handleReportDownload("csv")}>
              <Download className="w-4 h-4" aria-hidden="true" /> CSV
            </Button>
            <Button variant="secondary" onClick={() => handleReportDownload("json")}>
              <Download className="w-4 h-4" aria-hidden="true" /> JSON
            </Button>
          </div>
        </div>

        {/* 10-Tab Bar */}
        <div
          role="tablist"
          aria-label="Shipment workspace tabs"
          className="flex items-center gap-1 overflow-x-auto border-b border-[var(--border)] pb-1"
        >
          {TABS.map((t) => {
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setActiveTab(t.id)}
                className={`px-3 py-2 rounded-t-lg text-xs font-medium whitespace-nowrap transition-colors cursor-pointer ${
                  active
                    ? "bg-[var(--brand-primary-soft)] text-[var(--accent-text)] border-b-2 border-[var(--brand-primary)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-surface-secondary)]"
                }`}
              >
                {t.label}
                {t.id === "documents" && ` (${documents.length})`}
                {t.id === "exceptions" && openFindings.length > 0 && ` (${openFindings.length})`}
                {t.id === "custody" && custody.length > 0 && ` (${custody.length})`}
              </button>
            );
          })}
        </div>

        {/* Tab Panels */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            {shipment && (
              <SurfaceCard className="space-y-4">
                <ShipmentProgress operationalStatus={shipment.operational_status || "draft"} />
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 pt-2">
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[11px] text-[var(--text-muted)]">Packages</div>
                    <div className="text-sm font-semibold text-[var(--text-primary)] mt-0.5">
                      {shipment.package_count ?? "—"}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[11px] text-[var(--text-muted)]">Gross Weight</div>
                    <div className="text-sm font-semibold text-[var(--text-primary)] mt-0.5">
                      {shipment.gross_weight_kg ? `${shipment.gross_weight_kg} kg` : "—"}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[11px] text-[var(--text-muted)]">ETA</div>
                    <div className="text-sm font-semibold text-[var(--text-primary)] mt-0.5">
                      {shipment.expected_delivery_date || "Unscheduled"}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[11px] text-[var(--text-muted)]">Transporter</div>
                    <div className="text-sm font-semibold text-[var(--text-primary)] truncate mt-0.5">
                      {transporterName}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[11px] text-[var(--text-muted)]">Documents</div>
                    <div className="text-sm font-semibold text-[var(--text-primary)] mt-0.5">
                      {documents.length} uploaded
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[11px] text-[var(--text-muted)]">Custody Handovers</div>
                    <div className="text-sm font-semibold text-[var(--text-primary)] mt-0.5">
                      {custody.length} recorded
                    </div>
                  </div>
                </div>
              </SurfaceCard>
            )}

            {renderDocumentSection()}
            {latestRun && renderVerificationSection()}
          </div>
        )}

        {activeTab === "documents" && renderDocumentSection()}
        {activeTab === "verification" && renderVerificationSection()}

        {activeTab === "timeline" && (
          <div className="grid lg:grid-cols-3 gap-6">
            <SurfaceCard className="lg:col-span-2">
              <SectionTitle>Operational Shipment Timeline ({events.length})</SectionTitle>
              {events.length === 0 ? (
                <EmptyState title="No timeline events recorded yet" />
              ) : (
                <ActivityTimeline events={events} />
              )}
            </SurfaceCard>

            <SurfaceCard className="space-y-4">
              <SectionTitle>Record Milestone Event</SectionTitle>
              <div className="space-y-3 text-xs">
                <div>
                  <label className="block font-medium text-[var(--text-primary)] mb-1">
                    Event Title
                  </label>
                  <input
                    value={evTitle}
                    onChange={(e) => setEvTitle(e.target.value)}
                    placeholder="Arrived at Mumbai Port Gate"
                    className={INPUT_CLASSES}
                  />
                </div>
                <div>
                  <label className="block font-medium text-[var(--text-primary)] mb-1">
                    Location
                  </label>
                  <input
                    value={evLocation}
                    onChange={(e) => setEvLocation(e.target.value)}
                    placeholder="JNPT Terminal 2"
                    className={INPUT_CLASSES}
                  />
                </div>
                <div>
                  <label className="block font-medium text-[var(--text-primary)] mb-1">
                    Update Lifecycle Status (Optional)
                  </label>
                  <select
                    value={evOpStatus}
                    onChange={(e) => setEvOpStatus(e.target.value)}
                    className={`${SELECT_CLASSES} w-full`}
                  >
                    <option value="">Keep current status</option>
                    <option value="booked">Booked</option>
                    <option value="in_transit">In Transit</option>
                    <option value="at_warehouse">At Warehouse</option>
                    <option value="delayed">Delayed</option>
                    <option value="delivered">Delivered</option>
                    <option value="closed">Closed</option>
                    <option value="exception">Exception</option>
                  </select>
                </div>
                <Button
                  size="sm"
                  disabled={!evTitle.trim() || addEventMut.isPending}
                  onClick={() => addEventMut.mutate()}
                >
                  <Plus className="w-3.5 h-3.5" />
                  Record Event
                </Button>
              </div>
            </SurfaceCard>
          </div>
        )}

        {activeTab === "custody" && (
          <div className="grid lg:grid-cols-3 gap-6">
            <SurfaceCard className="lg:col-span-2">
              <SectionTitle>Chain-of-Custody Handovers ({custody.length})</SectionTitle>
              {custody.length === 0 ? (
                <EmptyState
                  title="No custody handovers recorded"
                  description="Record each sender-to-receiver handover to verify custody continuity and quantities."
                />
              ) : (
                <div className="space-y-3">
                  {custody.map((h: any) => (
                    <div
                      key={h.id}
                      className="p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/50 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="font-semibold text-sm text-[var(--text-primary)]">
                          #{h.sequence_no} · {h.sender_name} → {h.receiver_name}
                        </div>
                        <div className="flex items-center gap-2">
                          <StatusBadge status={h.condition_status} />
                          <StatusBadge status={h.verification_status} />
                        </div>
                      </div>
                      <div className="text-[var(--text-secondary)]">
                        Location: {h.location_name} ·{" "}
                        {new Date(h.handed_over_at).toLocaleString()}
                      </div>
                      {(h.quantity_expected !== null || h.quantity_received !== null) && (
                        <div className="font-mono text-[var(--text-primary)]">
                          Expected: {h.quantity_expected ?? "—"} {h.unit || ""} | Received:{" "}
                          {h.quantity_received ?? "—"} {h.unit || ""}
                        </div>
                      )}
                      {h.acknowledged_by && (
                        <div className="text-[var(--status-pass-text)] inline-flex items-center gap-1">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Acknowledged by {h.acknowledged_by} (
                          {h.acknowledgment_type})
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </SurfaceCard>

            <SurfaceCard className="space-y-3">
              <SectionTitle>Record Custody Handover</SectionTitle>
              <div className="space-y-2.5 text-xs">
                <input
                  value={hoSender}
                  onChange={(e) => setHoSender(e.target.value)}
                  placeholder="Sender name (e.g. Export Hub)"
                  className={INPUT_CLASSES}
                />
                <input
                  value={hoReceiver}
                  onChange={(e) => setHoReceiver(e.target.value)}
                  placeholder="Receiver name (e.g. Carrier)"
                  className={INPUT_CLASSES}
                />
                <input
                  value={hoLocation}
                  onChange={(e) => setHoLocation(e.target.value)}
                  placeholder="Handover location"
                  className={INPUT_CLASSES}
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    value={hoQtyExp}
                    onChange={(e) => setHoQtyExp(e.target.value)}
                    placeholder="Qty expected"
                    type="number"
                    className={INPUT_CLASSES}
                  />
                  <input
                    value={hoQtyRec}
                    onChange={(e) => setHoQtyRec(e.target.value)}
                    placeholder="Qty received"
                    type="number"
                    className={INPUT_CLASSES}
                  />
                </div>
                <select
                  value={hoCondition}
                  onChange={(e) => setHoCondition(e.target.value)}
                  className={`${SELECT_CLASSES} w-full`}
                >
                  <option value="good">Condition: Good</option>
                  <option value="sealed">Condition: Sealed</option>
                  <option value="shortage">Condition: Shortage</option>
                  <option value="damaged">Condition: Damaged</option>
                </select>
                <select
                  value={hoAckType}
                  onChange={(e) => setHoAckType(e.target.value)}
                  className={`${SELECT_CLASSES} w-full`}
                >
                  <option value="digital_ack">Digital Acknowledgment</option>
                  <option value="signature">Signature</option>
                  <option value="otp">OTP</option>
                  <option value="pending">Pending Proof</option>
                </select>
                <input
                  value={hoAckBy}
                  onChange={(e) => setHoAckBy(e.target.value)}
                  placeholder="Acknowledged by (name)"
                  className={INPUT_CLASSES}
                />
                <Button
                  size="sm"
                  disabled={!hoSender || !hoReceiver || !hoLocation || addCustodyMut.isPending}
                  onClick={() => addCustodyMut.mutate()}
                >
                  Record Handover
                </Button>
              </div>
            </SurfaceCard>
          </div>
        )}

        {activeTab === "transport" && (
          <SurfaceCard className="space-y-4">
            <SectionTitle>Transport &amp; Schedule Details</SectionTitle>
            {shipment && (
              <div className="grid sm:grid-cols-3 gap-4 text-xs">
                <div>
                  <div className="text-[var(--text-muted)]">Mode</div>
                  <div className="font-semibold text-[var(--text-primary)] uppercase mt-0.5">
                    {shipment.transport_mode}
                  </div>
                </div>
                <div>
                  <div className="text-[var(--text-muted)]">Assigned Transporter</div>
                  <div className="font-semibold text-[var(--text-primary)] mt-0.5">
                    {transporterName}
                  </div>
                </div>
                <div>
                  <div className="text-[var(--text-muted)]">Container / Tracking IDs</div>
                  <div className="font-mono text-[var(--text-primary)] mt-0.5">
                    {shipment.container_numbers || "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[var(--text-muted)]">Expected Dispatch</div>
                  <div className="text-[var(--text-primary)] mt-0.5">
                    {shipment.expected_dispatch_date || "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[var(--text-muted)]">Expected Delivery (ETA)</div>
                  <div className="text-[var(--text-primary)] mt-0.5">
                    {shipment.expected_delivery_date || "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[var(--text-muted)]">Actual Delivery</div>
                  <div className="text-[var(--text-primary)] mt-0.5">
                    {shipment.actual_delivery_date || "Pending"}
                  </div>
                </div>
              </div>
            )}
          </SurfaceCard>
        )}

        {activeTab === "exceptions" && (
          <SurfaceCard>
            <SectionTitle
              right={
                <Link
                  href={`/findings?shipment_id=${id}`}
                  className="text-xs font-medium text-[var(--accent-text)] hover:underline"
                >
                  Open in Findings Workspace →
                </Link>
              }
            >
              Shipment Exceptions ({findings.length})
            </SectionTitle>
            {findings.length === 0 ? (
              <EmptyState title="No verification exceptions recorded for this shipment" />
            ) : (
              <div className="space-y-3">
                {findings.map((f: any) => (
                  <div
                    key={f.id}
                    className="p-3.5 rounded-lg border border-[var(--border)] flex flex-wrap items-start justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={f.severity} label={`${f.rule_code} · ${f.severity}`} />
                        <span className="text-sm font-medium text-[var(--text-primary)]">
                          {f.title}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--text-secondary)]">{f.explanation}</p>
                    </div>
                    <StatusBadge status={f.status} />
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>
        )}

        {activeTab === "expenses" && (
          <div className="space-y-4">
            <SurfaceCard>
              <SectionTitle
                right={
                  <Link href="/expenses" className="text-xs font-medium text-[var(--accent-text)] hover:underline">
                    Manage in Expense Intelligence →
                  </Link>
                }
              >
                Shipment Expenses ({shipExpenses.length})
              </SectionTitle>
              {shipExpenses.length === 0 ? (
                <EmptyState
                  title="No expenses recorded for this shipment"
                  description="Record fuel, toll, detention, or demurrage charges in Expense Intelligence to detect leakage."
                />
              ) : (
                <div className="space-y-2.5 text-xs">
                  {shipExpenses.map((e: any) => (
                    <div
                      key={e.id}
                      className="p-3 rounded-lg border border-[var(--border)] flex flex-wrap items-center justify-between gap-2"
                    >
                      <div>
                        <div className="font-semibold text-[var(--text-primary)] uppercase">
                          {e.category} · {e.description}
                        </div>
                        <div className="text-[var(--text-secondary)]">
                          Expected {e.currency} {e.expected_amount} · Actual {e.currency} {e.actual_amount}
                        </div>
                        {e.leakage_reason && (
                          <div className="text-[var(--status-fail-text)]">{e.leakage_reason}</div>
                        )}
                      </div>
                      <StatusBadge status={e.status} />
                    </div>
                  ))}
                </div>
              )}
            </SurfaceCard>

            <SurfaceCard>
              <SectionTitle
                right={
                  <Link href="/freight-audit" className="text-xs font-medium text-[var(--accent-text)] hover:underline">
                    Open Freight Audit →
                  </Link>
                }
              >
                Freight Invoices ({shipFreightInvoices.length})
              </SectionTitle>
              {shipFreightInvoices.length === 0 ? (
                <EmptyState title="No freight invoices linked to this shipment" />
              ) : (
                <div className="space-y-2.5 text-xs">
                  {shipFreightInvoices.map((inv: any) => (
                    <div
                      key={inv.id}
                      className="p-3 rounded-lg border border-[var(--border)] flex flex-wrap items-center justify-between gap-2"
                    >
                      <div>
                        <div className="font-semibold text-[var(--text-primary)]">
                          {inv.invoice_number}
                        </div>
                        <div className="text-[var(--text-secondary)]">
                          Expected {inv.currency} {inv.expected_amount} · Billed {inv.currency}{" "}
                          {inv.total_billed_amount} (Variance {inv.variance_amount})
                        </div>
                      </div>
                      <StatusBadge status={inv.audit_status} />
                    </div>
                  ))}
                </div>
              )}
            </SurfaceCard>
          </div>
        )}

        {activeTab === "financials" && (
          <SurfaceCard className="space-y-4">
            <SectionTitle
              right={
                <Link href="/financial-closure" className="text-xs font-medium text-[var(--accent-text)] hover:underline">
                  Manage Shipment-to-Cash Closure →
                </Link>
              }
            >
              Shipment-to-Cash Closure
            </SectionTitle>
            {!shipClosure ? (
              <div className="text-xs text-[var(--text-muted)]">Loading financial closure record...</div>
            ) : (
              <div className="space-y-4 text-xs">
                <div className="grid sm:grid-cols-4 gap-3">
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[var(--text-muted)]">AR Customer Billed</div>
                    <div className="font-semibold text-sm text-[var(--text-primary)] mt-0.5">
                      {shipClosure.currency} {shipClosure.customer_billed_amount}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[var(--text-muted)]">AP Transporter Payable</div>
                    <div className="font-semibold text-sm text-[var(--text-primary)] mt-0.5">
                      {shipClosure.currency} {shipClosure.transporter_payable_amount}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[var(--text-muted)]">Recorded Expenses</div>
                    <div className="font-semibold text-sm text-[var(--text-primary)] mt-0.5">
                      {shipClosure.currency} {shipClosure.total_expenses_amount}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)]">
                    <div className="text-[var(--text-muted)]">Net Margin</div>
                    <div className="font-semibold text-sm text-[var(--text-primary)] mt-0.5">
                      {shipClosure.currency} {shipClosure.net_margin_amount}
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <StatusBadge status={shipClosure.closure_status} />
                  <span className="text-[var(--text-secondary)]">
                    Delivery: {shipClosure.delivery_confirmed ? "Confirmed" : "Pending"} · POD:{" "}
                    {shipClosure.pod_received ? "Received" : "Pending"} · Freight:{" "}
                    {shipClosure.freight_reconciled ? "Reconciled" : "Pending"} · Payment:{" "}
                    {shipClosure.payment_settled ? "Settled" : "Pending"}
                  </span>
                </div>
              </div>
            )}
          </SurfaceCard>
        )}

        {activeTab === "audit" && (
          <SurfaceCard>
            <SectionTitle>Shipment Activity &amp; Audit Trail ({events.length})</SectionTitle>
            {events.length === 0 ? (
              <EmptyState title="No activity events recorded" />
            ) : (
              <ActivityTimeline events={events} />
            )}
          </SurfaceCard>
        )}
      </div>
    </AppShell>
  );
}
