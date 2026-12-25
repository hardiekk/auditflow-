"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Columns3,
  Database,
  DollarSign,
  Download,
  FileCheck2,
  MoreVertical,
  Navigation,
  Package,
  ShieldAlert,
  Timer,
} from "lucide-react";
import { ControlTowerMap } from "@/components/maps/ControlTowerMap";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { AIInsightCard, type GroundedInsight } from "@/components/ui/AIInsightCard";
import { KPIStatCard, TrendIndicator } from "@/components/ui/KPIStatCard";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { AlertBanner, RiskBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch, downloadAuthorizedFile } from "@/lib/api";

interface DashboardSummary {
  window: { range: string; start_date: string; end_date: string };
  metrics: {
    total_shipments: number;
    awaiting_processing: number;
    completed_verification_runs: number;
    requiring_review: number;
    open_discrepancies: number;
    high_priority_findings: number;
    documents_processed: number;
    recently_corrected_documents: number;
  };
  kpi: {
    active_shipments: {
      value: number;
      total_shipments: number;
      delta_pct: number | null;
      period_created: number;
      previous_period_created: number;
    };
    in_transit_shipments: { value: number; at_warehouse: number };
    pending_shipments: {
      value: number;
      pending_doc_verification: number;
      pending_milestones: number;
    };
    on_time_delivery: {
      value_pct: number | null;
      evaluated_count: number;
      on_time_count: number;
    };
    delayed_shipments: { value: number; avg_delay_hours: number };
    high_risk_shipments: { value: number; medium_risk: number };
    pending_document_verification: {
      value: number;
      awaiting_processing: number;
      requiring_review: number;
    };
    open_operational_exceptions: {
      value: number;
      open_findings: number;
      custody_gaps: number;
    };
    financial_discrepancies: { value: number; note: string };
    avg_delivery_delay: {
      hours: number;
      delayed_count: number;
      warning: boolean;
    };
  };
  transporter_performance: {
    id: string;
    name: string;
    code: string;
    rating_score: number | null;
    shipment_count: number;
    delayed_count: number;
  }[];
  upcoming_milestones: {
    shipment_id: string;
    reference_number: string;
    destination: string;
    expected_delivery_date: string;
    operational_status: string;
  }[];
  map_preview: {
    shipment_id: string;
    lat: number;
    lng: number;
    location_name: string | null;
    is_simulated: boolean;
    deviation_flag: boolean;
  }[];
  performance_series: {
    date: string;
    label: string;
    created: number;
    delivered: number;
    delayed: number;
    pending: number;
  }[];
  operational_status_distribution: { status: string; count: number }[];
  operational_exceptions: {
    critical_exceptions: number;
    missing_documents: number;
    shipment_delays: number;
    quantity_mismatches: number;
    weight_mismatches: number;
    custody_gaps: number;
    expired_certificates: number;
    financial_discrepancies: number;
  };
  risk_overview: {
    high_risk: number;
    medium_risk: number;
    low_risk: number;
    unassessed: number;
    categories: { category: string; count: number }[];
    disclaimer: string;
  };
  insights: GroundedInsight[];
  recent_shipments: {
    id: string;
    reference_number: string;
    direction: string;
    customer_name: string;
    exporter_name: string;
    importer_name: string;
    origin_country: string | null;
    destination_country: string | null;
    transporter_name: string | null;
    operational_status: string;
    expected_delivery_date: string | null;
    risk_score: number | null;
    status: string;
    created_at: string;
    updated_at: string;
  }[];
  recent_activities: {
    id: string;
    action: string;
    entity_type: string;
    created_at: string;
  }[];
}

const CHART_TOOLTIP_STYLE = {
  backgroundColor: "var(--bg-surface)",
  borderColor: "var(--border-strong)",
  borderRadius: "10px",
  color: "var(--text-primary)",
  fontSize: "12px",
};

const ALL_COLUMNS = [
  { key: "customer", label: "Customer" },
  { key: "origin", label: "Origin" },
  { key: "destination", label: "Destination" },
  { key: "transporter", label: "Transporter" },
  { key: "op_status", label: "Current Status" },
  { key: "eta", label: "ETA" },
  { key: "risk", label: "Risk Score" },
  { key: "verification", label: "Verification" },
  { key: "updated", label: "Last Updated" },
] as const;

export default function DashboardPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [range, setRange] = useState<"today" | "7d" | "30d" | "90d" | "custom">("30d");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");

  // Table state (live backend query + interactive controls)
  const [tableSearch, setTableSearch] = useState("");
  const [tableOpStatus, setTableOpStatus] = useState("");
  const [tablePage, setTablePage] = useState(1);
  const [sortBy, setSortBy] = useState("updated_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);
  const [colPickerOpen, setColPickerOpen] = useState(false);
  const [visibleCols, setVisibleCols] = useState<Record<string, boolean>>({
    customer: true,
    origin: true,
    destination: true,
    transporter: true,
    op_status: true,
    eta: true,
    risk: true,
    verification: true,
    updated: true,
  });

  const summaryUrl = useMemo(() => {
    const params = new URLSearchParams({ range });
    if (range === "custom" && customStart && customEnd) {
      params.set("start_date", customStart);
      params.set("end_date", customEnd);
    }
    return `/dashboard/summary?${params.toString()}`;
  }, [range, customStart, customEnd]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard-summary", summaryUrl],
    queryFn: () => apiFetch<DashboardSummary>(summaryUrl),
  });

  const { data: tableData, isLoading: tableLoading } = useQuery({
    queryKey: ["dashboard-shipments", tableSearch, tableOpStatus, tablePage, sortBy, sortOrder],
    queryFn: () => {
      const p = new URLSearchParams({
        page: String(tablePage),
        page_size: "8",
        sort_by: sortBy,
        sort_order: sortOrder,
      });
      if (tableSearch) p.set("search", tableSearch);
      if (tableOpStatus) p.set("operational_status", tableOpStatus);
      return apiFetch<{ items: any[]; total: number; page: number; page_size: number }>(
        `/shipments?${p.toString()}`
      );
    },
  });

  const seedDemoMut = useMutation({
    mutationFn: () => apiFetch("/demo/seed", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["dashboard-shipments"] });
      qc.invalidateQueries({ queryKey: ["notifications-summary"] });
    },
  });

  const kpi = data?.kpi;
  const ex = data?.operational_exceptions;
  const risk = data?.risk_overview;
  const tableItems = tableData?.items || [];
  const totalPages = tableData ? Math.max(1, Math.ceil(tableData.total / tableData.page_size)) : 1;

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortOrder((o) => (o === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortOrder("desc");
    }
  };

  const toggleSelectAll = (checked: boolean) => {
    setSelectedIds(checked ? tableItems.map((s) => s.id) : []);
  };

  const toggleSelectOne = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Verification Dashboard"
          description="Unified command center for active shipments, operational exceptions, verification priority, and grounded insights."
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex items-center rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] p-0.5 text-xs">
                {(
                  [
                    { key: "today", label: "Today" },
                    { key: "7d", label: "7D" },
                    { key: "30d", label: "30D" },
                    { key: "90d", label: "90D" },
                    { key: "custom", label: "Custom" },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setRange(opt.key)}
                    className={`px-2.5 py-1.5 rounded-md font-medium transition-colors cursor-pointer ${
                      range === opt.key
                        ? "bg-[var(--brand-primary)] text-white"
                        : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              {range === "custom" && (
                <div className="flex items-center gap-1.5">
                  <input
                    type="date"
                    value={customStart}
                    onChange={(e) => setCustomStart(e.target.value)}
                    aria-label="Custom start date"
                    className={`${INPUT_CLASSES} py-1 text-xs w-36`}
                  />
                  <input
                    type="date"
                    value={customEnd}
                    onChange={(e) => setCustomEnd(e.target.value)}
                    aria-label="Custom end date"
                    className={`${INPUT_CLASSES} py-1 text-xs w-36`}
                  />
                </div>
              )}
              {data && data.metrics.total_shipments === 0 && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => seedDemoMut.mutate()}
                  disabled={seedDemoMut.isPending}
                >
                  <Database className="w-3.5 h-3.5" aria-hidden="true" />
                  {seedDemoMut.isPending ? "Loading Demo..." : "Load Demo Dataset"}
                </Button>
              )}
            </div>
          }
        />

        {error && <AlertBanner tone="fail">Failed to load dashboard summary.</AlertBanner>}

        {/* 8 Primary Command Center KPI Cards */}
        {isLoading ? (
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <LoadingSkeleton rows={2} />
            <LoadingSkeleton rows={2} />
            <LoadingSkeleton rows={2} />
            <LoadingSkeleton rows={2} />
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <Link href="/shipments" className="block">
              <KPIStatCard
                title="Active Shipments"
                value={kpi?.active_shipments.value ?? 0}
                subtitle={`${kpi?.active_shipments.total_shipments ?? 0} total shipments`}
                icon={<Package className="w-5 h-5" aria-hidden="true" />}
                tone="info"
                trend={<TrendIndicator value={kpi?.active_shipments.delta_pct} />}
              />
            </Link>

            <Link href="/control-tower" className="block">
              <KPIStatCard
                title="In-Transit Shipments"
                value={kpi?.in_transit_shipments?.value ?? 0}
                subtitle={`${kpi?.in_transit_shipments?.at_warehouse ?? 0} currently at warehouse`}
                icon={<Navigation className="w-5 h-5" aria-hidden="true" />}
                tone="info"
              />
            </Link>

            <Link href="/shipments?operational_status=delivered" className="block">
              <KPIStatCard
                title="On-Time Delivery"
                value={
                  kpi?.on_time_delivery.value_pct !== null &&
                  kpi?.on_time_delivery.value_pct !== undefined
                    ? `${kpi.on_time_delivery.value_pct}%`
                    : "—"
                }
                subtitle={
                  kpi?.on_time_delivery.evaluated_count
                    ? `${kpi.on_time_delivery.on_time_count}/${kpi.on_time_delivery.evaluated_count} on schedule`
                    : "No completed ETAs yet"
                }
                icon={<CheckCircle2 className="w-5 h-5" aria-hidden="true" />}
                tone="success"
              />
            </Link>

            <Link href="/delays" className="block">
              <KPIStatCard
                title="Delayed Shipments"
                value={kpi?.delayed_shipments?.value ?? 0}
                subtitle={`Avg delay ${kpi?.avg_delivery_delay.hours ?? 0}h`}
                icon={<Timer className="w-5 h-5" aria-hidden="true" />}
                tone={kpi?.avg_delivery_delay.warning ? "danger" : "info"}
              />
            </Link>

            <Link href="/shipments?risk_level=high" className="block">
              <KPIStatCard
                title="High-Risk Shipments"
                value={kpi?.high_risk_shipments?.value ?? 0}
                subtitle={`${kpi?.high_risk_shipments?.medium_risk ?? 0} medium priority`}
                icon={<ShieldAlert className="w-5 h-5" aria-hidden="true" />}
                tone={(kpi?.high_risk_shipments?.value ?? 0) > 0 ? "danger" : "success"}
              />
            </Link>

            <Link href="/documents" className="block">
              <KPIStatCard
                title="Pending Doc Verification"
                value={kpi?.pending_document_verification?.value ?? 0}
                subtitle={`${kpi?.pending_document_verification?.requiring_review ?? 0} requiring review`}
                icon={<FileCheck2 className="w-5 h-5" aria-hidden="true" />}
                tone="warning"
              />
            </Link>

            <Link href="/findings" className="block">
              <KPIStatCard
                title="Open Exceptions"
                value={kpi?.open_operational_exceptions?.value ?? 0}
                subtitle={`${kpi?.open_operational_exceptions?.open_findings ?? 0} findings · ${kpi?.open_operational_exceptions?.custody_gaps ?? 0} custody`}
                icon={<Clock className="w-5 h-5" aria-hidden="true" />}
                tone={(kpi?.open_operational_exceptions?.value ?? 0) > 0 ? "warning" : "success"}
              />
            </Link>

            <Link href="/reports" className="block">
              <KPIStatCard
                title="Financial Discrepancies"
                value={kpi?.financial_discrepancies?.value ?? 0}
                subtitle="Freight audit activates Stage 3"
                icon={<DollarSign className="w-5 h-5" aria-hidden="true" />}
                tone="info"
              />
            </Link>
          </div>
        )}

        {/* Onboarding Banner when Empty */}
        {data && data.metrics.total_shipments === 0 && (
          <SurfaceCard className="border-[var(--accent-subtle-border)] bg-[var(--brand-primary-soft)]/40">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="text-sm font-semibold text-[var(--text-primary)]">
                  Your organization workspace is ready
                </div>
                <p className="text-xs text-[var(--text-secondary)] max-w-2xl">
                  Create your first live shipment to upload trade documents and run R1–R10
                  verification, or load the clearly labeled DEMO-LOG-* dataset to explore
                  end-to-end logistics intelligence.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => seedDemoMut.mutate()}
                  disabled={seedDemoMut.isPending}
                >
                  Load Demo Dataset
                </Button>
                <Link
                  href="/shipments/new"
                  className="inline-flex items-center px-3.5 py-2 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white text-xs font-medium"
                >
                  + Create First Shipment
                </Link>
              </div>
            </div>
          </SurfaceCard>
        )}

        {/* A. Shipment Performance Overview + B. Shipment Status Distribution */}
        <div className="grid lg:grid-cols-3 gap-6">
          <SurfaceCard className="lg:col-span-2">
            <SectionTitle subtitle="Shipments created, delivered, delayed, and pending in selected window">
              Shipment Performance Overview
            </SectionTitle>
            {data && data.performance_series.length > 0 ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.performance_series}>
                    <defs>
                      <linearGradient id="afBlue" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#3978E8" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#3978E8" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: "var(--chart-axis)" }}
                      stroke="var(--chart-grid)"
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: "var(--chart-axis)" }}
                      stroke="var(--chart-grid)"
                    />
                    <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                    <Area
                      type="monotone"
                      dataKey="created"
                      name="Created"
                      stroke="#3978E8"
                      strokeWidth={2}
                      fill="url(#afBlue)"
                    />
                    <Area
                      type="monotone"
                      dataKey="delivered"
                      name="Delivered"
                      stroke="#18A879"
                      strokeWidth={2}
                      fillOpacity={0}
                    />
                    <Area
                      type="monotone"
                      dataKey="delayed"
                      name="Delayed"
                      stroke="#E35D6A"
                      strokeWidth={2}
                      fillOpacity={0}
                    />
                    <Area
                      type="monotone"
                      dataKey="pending"
                      name="Pending"
                      stroke="#E8A23A"
                      strokeWidth={1.75}
                      fillOpacity={0}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <EmptyState title="No performance series available yet" />
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle subtitle="Operational lifecycle breakdown">
              Shipment Status Distribution
            </SectionTitle>
            {data && data.operational_status_distribution.some((x) => x.count > 0) ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.operational_status_distribution}
                    layout="vertical"
                    margin={{ left: 10, right: 12 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                    <XAxis
                      type="number"
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: "var(--chart-axis)" }}
                    />
                    <YAxis
                      type="category"
                      dataKey="status"
                      width={92}
                      tick={{ fontSize: 11, fill: "var(--chart-axis)" }}
                      tickFormatter={(v) => String(v).replace(/_/g, " ")}
                    />
                    <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Shipments" fill="#3978E8" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <EmptyState
                title="No active lifecycle statuses"
                description="Create or seed shipments to visualize status distribution."
              />
            )}
          </SurfaceCard>
        </div>

        {/* C. Operational Exceptions + D. Risk Overview + F. AI Insights */}
        <div className="grid lg:grid-cols-3 gap-6">
          <SurfaceCard>
            <SectionTitle subtitle="Live exception counts across verification & custody">
              Operational Exceptions
            </SectionTitle>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              {[
                { label: "Critical Exceptions", val: ex?.critical_exceptions ?? 0, href: "/findings?severity=critical", tone: "danger" },
                { label: "Missing Documents", val: ex?.missing_documents ?? 0, href: "/findings?rule_code=R1", tone: "warning" },
                { label: "Shipment Delays", val: ex?.shipment_delays ?? 0, href: "/shipments?operational_status=delayed", tone: "danger" },
                { label: "Quantity Mismatches", val: ex?.quantity_mismatches ?? 0, href: "/findings?rule_code=R3", tone: "danger" },
                { label: "Weight Mismatches", val: ex?.weight_mismatches ?? 0, href: "/findings?rule_code=R4", tone: "warning" },
                { label: "Custody Gaps", val: ex?.custody_gaps ?? 0, href: "/custody", tone: "warning" },
                { label: "Expired Certificates", val: ex?.expired_certificates ?? 0, href: "/findings?rule_code=R5", tone: "warning" },
                { label: "Financial Discrepancies", val: ex?.financial_discrepancies ?? 0, href: "/reports", tone: "neutral" },
              ].map((item) => (
                <Link
                  key={item.label}
                  href={item.href}
                  className="p-3 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)]/60 hover:border-[var(--brand-primary)] transition-colors"
                >
                  <div className="text-[11px] text-[var(--text-muted)] truncate">{item.label}</div>
                  <div
                    className={`text-lg font-semibold tabular-nums mt-0.5 ${
                      item.val > 0 && item.tone === "danger"
                        ? "text-[var(--status-fail-text)]"
                        : item.val > 0 && item.tone === "warning"
                          ? "text-[var(--status-review-text)]"
                          : "text-[var(--text-primary)]"
                    }`}
                  >
                    {item.val}
                  </div>
                </Link>
              ))}
            </div>
          </SurfaceCard>

          <SurfaceCard className="flex flex-col justify-between gap-4">
            <div>
              <SectionTitle subtitle="Internal review-priority breakdown">
                Risk Overview
              </SectionTitle>
              <div className="space-y-3">
                {[
                  { label: "High Review Priority (>= 50)", val: risk?.high_risk ?? 0, color: "bg-[#E35D6A]" },
                  { label: "Medium Review Priority (20–49)", val: risk?.medium_risk ?? 0, color: "bg-[#E8A23A]" },
                  { label: "Low Review Priority (< 20)", val: risk?.low_risk ?? 0, color: "bg-[#18A879]" },
                  { label: "Unassessed Shipments", val: risk?.unassessed ?? 0, color: "bg-[#7B8797]" },
                ].map((tier) => {
                  const total = Math.max(1, data?.metrics.total_shipments ?? 1);
                  const pct = Math.min(100, Math.round((tier.val / total) * 100));
                  return (
                    <div key={tier.label} className="space-y-1 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="text-[var(--text-secondary)]">{tier.label}</span>
                        <span className="font-semibold text-[var(--text-primary)] tabular-nums">
                          {tier.val}
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-[var(--bg-surface-secondary)] overflow-hidden">
                        <div className={`h-full rounded-full ${tier.color}`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="p-2.5 rounded-lg bg-[var(--bg-surface-secondary)] border border-[var(--border)] text-[11px] text-[var(--text-muted)] flex items-start gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0 text-[var(--text-secondary)] mt-0.5" />
              <span>
                {risk?.disclaimer ||
                  "Internal risk scores are review-priority indicators only, not legal determinations or proof of fraud."}
              </span>
            </div>
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle subtitle="Evidence-backed alerts from live records">
              AI Insights
            </SectionTitle>
            {data && data.insights.length > 0 ? (
              <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
                {data.insights.map((ins) => (
                  <AIInsightCard key={ins.id} insight={ins} />
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<AlertTriangle className="w-6 h-6" />}
                title="No active anomalies detected"
                description="Actionable insights appear automatically when delays, mismatches, custody gaps, or expiring certificates are detected."
              />
            )}
          </SurfaceCard>
        </div>

        {/* G. Transporter Performance, H. Upcoming Milestones & K. Live Shipment Map Preview */}
        <div className="grid lg:grid-cols-3 gap-6">
          <SurfaceCard>
            <SectionTitle
              subtitle="Carrier workload & delay exposure"
              right={
                <Link href="/transport" className="text-xs font-medium text-[var(--accent-text)] hover:underline">
                  Manage Fleet →
                </Link>
              }
            >
              Transporter Performance
            </SectionTitle>
            {data && data.transporter_performance?.length > 0 ? (
              <div className="space-y-2.5 text-xs">
                {data.transporter_performance.map((t) => (
                  <div
                    key={t.id}
                    className="p-3 rounded-lg border border-[var(--border)] flex items-center justify-between gap-2"
                  >
                    <div>
                      <div className="font-semibold text-[var(--text-primary)]">{t.name}</div>
                      <div className="text-[var(--text-muted)]">
                        {t.shipment_count} shipment(s) · Rating {t.rating_score ?? "—"}
                      </div>
                    </div>
                    <StatusBadge
                      status={t.delayed_count > 0 ? "DELAYED" : "PASS"}
                      label={t.delayed_count > 0 ? `${t.delayed_count} delayed` : "On Track"}
                    />
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState title="No transporters registered yet" />
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle
              subtitle="Next expected delivery windows"
              right={
                <Link href="/timeline" className="text-xs font-medium text-[var(--accent-text)] hover:underline">
                  Timeline →
                </Link>
              }
            >
              Upcoming Milestones
            </SectionTitle>
            {data && data.upcoming_milestones?.length > 0 ? (
              <div className="space-y-2.5 text-xs">
                {data.upcoming_milestones.map((m) => (
                  <Link
                    key={m.shipment_id}
                    href={`/shipments/${m.shipment_id}`}
                    className="p-3 rounded-lg border border-[var(--border)] flex items-center justify-between gap-2 hover:border-[var(--brand-primary)] transition-colors"
                  >
                    <div>
                      <div className="font-semibold text-[var(--accent-text)]">
                        {m.reference_number}
                      </div>
                      <div className="text-[var(--text-muted)]">
                        Dest: {m.destination} · ETA {m.expected_delivery_date}
                      </div>
                    </div>
                    <StatusBadge status={m.operational_status} />
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyState title="No scheduled delivery ETAs yet" />
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle
              subtitle="Latest observed / simulated positions"
              right={
                <Link href="/control-tower" className="text-xs font-medium text-[var(--accent-text)] hover:underline">
                  Control Tower →
                </Link>
              }
            >
              Live Shipment Map Preview
            </SectionTitle>
            {data && data.map_preview?.length > 0 ? (
              <ControlTowerMap
                heightClass="h-56"
                shipments={data.map_preview.map((p) => ({
                  shipment_id: p.shipment_id,
                  reference_number: p.location_name || p.shipment_id.slice(0, 8),
                  operational_status: p.deviation_flag ? "delayed" : "in_transit",
                  risk_score: 0,
                  lat: p.lat,
                  lng: p.lng,
                  location_name: p.location_name,
                  is_simulated: p.is_simulated,
                  deviation_flag: p.deviation_flag,
                }))}
                onSelectShipment={(sid) => router.push(`/shipments/${sid}`)}
              />
            ) : (
              <EmptyState
                title="No location pings recorded yet"
                description="Open Control Tower or Tracking to record observations or load demo telemetry."
              />
            )}
          </SurfaceCard>
        </div>

        {/* E. Wide Recent Shipments Data Table */}
        <SurfaceCard padded={false} className="overflow-hidden">
          <div className="p-4 sm:p-5 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Recent Shipments ({tableData?.total ?? 0})
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Click any shipment row to inspect documents, verification findings, timeline, and
                custody.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <input
                value={tableSearch}
                onChange={(e) => {
                  setTableSearch(e.target.value);
                  setTablePage(1);
                }}
                placeholder="Filter shipments..."
                aria-label="Filter recent shipments"
                className={`${INPUT_CLASSES} w-44 sm:w-56 py-1.5 text-xs`}
              />
              <select
                value={tableOpStatus}
                onChange={(e) => {
                  setTableOpStatus(e.target.value);
                  setTablePage(1);
                }}
                aria-label="Filter by operational status"
                className={`${SELECT_CLASSES} py-1.5 text-xs`}
              >
                <option value="">All statuses</option>
                <option value="draft">Draft</option>
                <option value="booked">Booked</option>
                <option value="in_transit">In Transit</option>
                <option value="at_warehouse">At Warehouse</option>
                <option value="delayed">Delayed</option>
                <option value="delivered">Delivered</option>
                <option value="closed">Closed</option>
                <option value="exception">Exception</option>
              </select>

              <div className="relative">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setColPickerOpen((v) => !v)}
                >
                  <Columns3 className="w-3.5 h-3.5" aria-hidden="true" />
                  Columns
                </Button>
                {colPickerOpen && (
                  <div className="absolute right-0 mt-1.5 w-48 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-lg p-2.5 z-30 space-y-1.5 text-xs">
                    {ALL_COLUMNS.map((c) => (
                      <label key={c.key} className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={visibleCols[c.key]}
                          onChange={(e) =>
                            setVisibleCols((prev) => ({ ...prev, [c.key]: e.target.checked }))
                          }
                        />
                        <span>{c.label}</span>
                      </label>
                    ))}
                  </div>
                )}
              </div>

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
            </div>
          </div>

          {tableLoading ? (
            <div className="p-5">
              <LoadingSkeleton rows={4} />
            </div>
          ) : tableItems.length === 0 ? (
            <EmptyState
              title="No shipments match your filters"
              description="Try clearing search/status filters or create a new shipment."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)] text-left border-b border-[var(--border)]">
                    <tr>
                      <th className="px-4 py-3 w-8">
                        <input
                          type="checkbox"
                          aria-label="Select all visible shipments"
                          checked={
                            tableItems.length > 0 && selectedIds.length === tableItems.length
                          }
                          onChange={(e) => toggleSelectAll(e.target.checked)}
                        />
                      </th>
                      <th className="px-3 py-3">
                        <button
                          type="button"
                          onClick={() => toggleSort("reference_number")}
                          className="font-semibold hover:text-[var(--text-primary)] cursor-pointer"
                        >
                          Shipment ID
                        </button>
                      </th>
                      {visibleCols.customer && <th className="px-3 py-3">Customer</th>}
                      {visibleCols.origin && <th className="px-3 py-3">Origin</th>}
                      {visibleCols.destination && <th className="px-3 py-3">Destination</th>}
                      {visibleCols.transporter && <th className="px-3 py-3">Transporter</th>}
                      {visibleCols.op_status && (
                        <th className="px-3 py-3">
                          <button
                            type="button"
                            onClick={() => toggleSort("operational_status")}
                            className="font-semibold hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            Current Status
                          </button>
                        </th>
                      )}
                      {visibleCols.eta && (
                        <th className="px-3 py-3">
                          <button
                            type="button"
                            onClick={() => toggleSort("expected_delivery_date")}
                            className="font-semibold hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            ETA
                          </button>
                        </th>
                      )}
                      {visibleCols.risk && (
                        <th className="px-3 py-3">
                          <button
                            type="button"
                            onClick={() => toggleSort("risk_score_cached")}
                            className="font-semibold hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            Risk Score
                          </button>
                        </th>
                      )}
                      {visibleCols.verification && <th className="px-3 py-3">Verification</th>}
                      {visibleCols.updated && (
                        <th className="px-3 py-3">
                          <button
                            type="button"
                            onClick={() => toggleSort("updated_at")}
                            className="font-semibold hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            Last Updated
                          </button>
                        </th>
                      )}
                      <th className="px-3 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {tableItems.map((s) => (
                      <tr
                        key={s.id}
                        onClick={() => router.push(`/shipments/${s.id}`)}
                        className="hover:bg-[var(--bg-surface-secondary)]/70 transition-colors cursor-pointer"
                      >
                        <td
                          className="px-4 py-3"
                          onClick={(e) => {
                            e.stopPropagation();
                          }}
                        >
                          <input
                            type="checkbox"
                            aria-label={`Select ${s.reference_number}`}
                            checked={selectedIds.includes(s.id)}
                            onChange={() => toggleSelectOne(s.id)}
                          />
                        </td>
                        <td className="px-3 py-3 font-semibold text-[var(--accent-text)] whitespace-nowrap">
                          {s.reference_number}
                        </td>
                        {visibleCols.customer && (
                          <td className="px-3 py-3 text-[var(--text-primary)] font-medium">
                            {s.customer_name || s.importer_name}
                          </td>
                        )}
                        {visibleCols.origin && (
                          <td className="px-3 py-3 text-[var(--text-secondary)]">
                            {s.origin_country || "—"}
                          </td>
                        )}
                        {visibleCols.destination && (
                          <td className="px-3 py-3 text-[var(--text-secondary)]">
                            {s.destination_country || "—"}
                          </td>
                        )}
                        {visibleCols.transporter && (
                          <td className="px-3 py-3 text-[var(--text-secondary)] capitalize">
                            {s.transport_mode}
                          </td>
                        )}
                        {visibleCols.op_status && (
                          <td className="px-3 py-3">
                            <StatusBadge status={s.operational_status || "draft"} />
                          </td>
                        )}
                        {visibleCols.eta && (
                          <td className="px-3 py-3 text-[var(--text-secondary)] tabular-nums whitespace-nowrap">
                            {s.expected_delivery_date || "—"}
                          </td>
                        )}
                        {visibleCols.risk && (
                          <td className="px-3 py-3">
                            <RiskBadge score={s.risk_score_cached} />
                          </td>
                        )}
                        {visibleCols.verification && (
                          <td className="px-3 py-3">
                            <StatusBadge status={s.status} />
                          </td>
                        )}
                        {visibleCols.updated && (
                          <td className="px-3 py-3 text-[var(--text-muted)] tabular-nums whitespace-nowrap">
                            {new Date(s.updated_at).toLocaleDateString()}
                          </td>
                        )}
                        <td
                          className="px-3 py-3 text-right relative"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <button
                            type="button"
                            aria-label={`Actions for ${s.reference_number}`}
                            onClick={() =>
                              setOpenMenuId((cur) => (cur === s.id ? null : s.id))
                            }
                            className="p-1 rounded-md hover:bg-[var(--bg-surface-hover)] text-[var(--text-secondary)] cursor-pointer"
                          >
                            <MoreVertical className="w-4 h-4" />
                          </button>
                          {openMenuId === s.id && (
                            <div className="absolute right-3 mt-1 w-44 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-xl p-1.5 z-30 text-left">
                              <Link
                                href={`/shipments/${s.id}`}
                                className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-[var(--text-primary)]"
                              >
                                Open Workspace
                              </Link>
                              <Link
                                href={`/shipments/${s.id}/compare`}
                                className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-[var(--text-primary)]"
                              >
                                Compare Documents
                              </Link>
                              <Link
                                href={`/findings?shipment_id=${s.id}`}
                                className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-[var(--text-primary)]"
                              >
                                Inspect Findings
                              </Link>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="px-4 py-3 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
                <span>
                  {selectedIds.length > 0
                    ? `${selectedIds.length} row(s) selected`
                    : `Page ${tablePage} of ${totalPages}`}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={tablePage <= 1}
                    onClick={() => setTablePage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={tablePage >= totalPages}
                    onClick={() => setTablePage((p) => p + 1)}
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
