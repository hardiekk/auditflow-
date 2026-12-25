import React from "react";
import { Check, MapPin, ShieldCheck } from "lucide-react";
import { StatusBadge } from "./StatusBadge";

export interface TimelineEventItem {
  id: string;
  event_type: string;
  operational_status?: string | null;
  title: string;
  description?: string | null;
  location_name?: string | null;
  occurred_at: string;
  source_type?: string;
  shipment_reference?: string;
  shipment_id?: string;
}

export function ActivityTimeline({ events }: { events: TimelineEventItem[] }) {
  return (
    <ol className="relative border-l border-[var(--border-strong)] ml-3 space-y-5">
      {events.map((ev) => (
        <li key={ev.id} className="ml-5 relative">
          <span
            className="absolute -left-[27px] top-1 w-3 h-3 rounded-full bg-[var(--brand-primary)] ring-4 ring-[var(--bg-surface)]"
            aria-hidden="true"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-[var(--text-primary)]">{ev.title}</span>
              {ev.operational_status && <StatusBadge status={ev.operational_status} />}
              {ev.source_type && (
                <span className="text-[11px] px-2 py-0.5 rounded bg-[var(--bg-surface-secondary)] text-[var(--text-muted)] border border-[var(--border)]">
                  {ev.source_type}
                </span>
              )}
            </div>
            <time className="text-xs text-[var(--text-muted)] tabular-nums">
              {new Date(ev.occurred_at).toLocaleString()}
            </time>
          </div>
          {ev.description && (
            <p className="text-xs text-[var(--text-secondary)] mt-1">{ev.description}</p>
          )}
          {ev.location_name && (
            <div className="inline-flex items-center gap-1 text-xs text-[var(--text-muted)] mt-1">
              <MapPin className="w-3 h-3" aria-hidden="true" />
              {ev.location_name}
            </div>
          )}
        </li>
      ))}
    </ol>
  );
}

const LIFECYCLE_STEPS = [
  { key: "draft", label: "Draft" },
  { key: "booked", label: "Booked" },
  { key: "in_transit", label: "In Transit" },
  { key: "at_warehouse", label: "At Warehouse" },
  { key: "delivered", label: "Delivered" },
  { key: "closed", label: "Closed" },
];

export function ShipmentProgress({ operationalStatus }: { operationalStatus: string }) {
  const isExceptionOrDelay = operationalStatus === "delayed" || operationalStatus === "exception";
  const activeIdx = LIFECYCLE_STEPS.findIndex((s) => s.key === operationalStatus);
  const effectiveIdx = isExceptionOrDelay ? 2 : Math.max(0, activeIdx);

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-[var(--text-secondary)] inline-flex items-center gap-1.5">
          <ShieldCheck className="w-3.5 h-3.5 text-[var(--brand-primary)]" aria-hidden="true" />
          Shipment Lifecycle Stage
        </span>
        <StatusBadge status={operationalStatus} />
      </div>
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
        {LIFECYCLE_STEPS.map((step, i) => {
          const completed = i < effectiveIdx || (i === effectiveIdx && operationalStatus === "closed");
          const current = i === effectiveIdx && operationalStatus !== "closed";
          return (
            <div
              key={step.key}
              className={`px-2.5 py-2 rounded-lg border text-xs font-medium flex items-center gap-1.5 ${
                completed
                  ? "bg-[var(--status-pass-bg)] border-[var(--status-pass-border)] text-[var(--status-pass-text)]"
                  : current
                    ? isExceptionOrDelay
                      ? "bg-[var(--status-fail-bg)] border-[var(--status-fail-border)] text-[var(--status-fail-text)]"
                      : "bg-[var(--brand-primary-soft)] border-[var(--accent-subtle-border)] text-[var(--accent-text)]"
                    : "bg-[var(--bg-surface-secondary)] border-[var(--border)] text-[var(--text-muted)]"
              }`}
            >
              {completed && <Check className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />}
              <span className="truncate">{step.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

