import React from "react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";

export function TrendIndicator({
  value,
  suffix = "%",
  invertColor = false,
}: {
  value: number | null | undefined;
  suffix?: string;
  invertColor?: boolean;
}) {
  if (value === null || value === undefined) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-[var(--text-muted)]">
        <Minus className="w-3.5 h-3.5" aria-hidden="true" />
        No prior baseline
      </span>
    );
  }

  const positive = value > 0;
  const good = invertColor ? !positive : positive;
  const color =
    value === 0
      ? "text-[var(--text-muted)]"
      : good
        ? "text-[var(--status-pass-text)]"
        : "text-[var(--status-fail-text)]";

  return (
    <span className={`inline-flex items-center gap-0.5 text-xs font-medium tabular-nums ${color}`}>
      {positive ? (
        <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
      ) : value < 0 ? (
        <ArrowDownRight className="w-3.5 h-3.5" aria-hidden="true" />
      ) : (
        <Minus className="w-3.5 h-3.5" aria-hidden="true" />
      )}
      {positive ? `+${value}` : value}
      {suffix}
    </span>
  );
}

export function KPIStatCard({
  title,
  value,
  subtitle,
  icon,
  tone = "info",
  trend,
  footer,
}: {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  tone?: "info" | "warning" | "success" | "danger";
  trend?: React.ReactNode;
  footer?: React.ReactNode;
}) {
  const iconToneMap = {
    info: "bg-[var(--brand-primary-soft)] text-[var(--accent-text)]",
    warning: "bg-[var(--status-review-bg)] text-[var(--status-review-text)]",
    success: "bg-[var(--status-pass-bg)] text-[var(--status-pass-text)]",
    danger: "bg-[var(--status-fail-bg)] text-[var(--status-fail-text)]",
  };

  return (
    <div className="rounded-xl bg-[var(--bg-surface)] border border-[var(--border)] p-5 shadow-[0_1px_3px_rgba(24,34,48,0.04)] hover:border-[var(--border-strong)] transition-colors flex flex-col justify-between gap-3">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1 min-w-0">
          <div className="text-xs font-medium text-[var(--text-muted)] uppercase tracking-wider">
            {title}
          </div>
          <div className="text-2xl sm:text-[26px] font-semibold tracking-tight text-[var(--text-primary)] tabular-nums">
            {value}
          </div>
        </div>
        <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${iconToneMap[tone]}`}>
          {icon}
        </div>
      </div>

      {(subtitle || trend || footer) && (
        <div className="pt-2 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="text-[var(--text-secondary)]">{subtitle}</div>
          {trend}
          {footer}
        </div>
      )}
    </div>
  );
}

