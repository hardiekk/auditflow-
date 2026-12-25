import React from "react";
import Link from "next/link";
import { ArrowRight, Sparkles } from "lucide-react";
import { StatusBadge } from "./StatusBadge";

export interface GroundedInsight {
  id: string;
  category: string;
  severity: string;
  title: string;
  explanation: string;
  shipment_id: string | null;
  shipment_reference: string | null;
  evidence: string;
  recommended_action: string;
  action_href: string;
}

export function AIInsightCard({ insight }: { insight: GroundedInsight }) {
  return (
    <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/70 hover:bg-[var(--bg-surface-secondary)] transition-colors space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Sparkles className="w-4 h-4 text-[var(--brand-primary)] shrink-0" aria-hidden="true" />
          <span className="font-semibold text-sm text-[var(--text-primary)] truncate">
            {insight.title}
          </span>
        </div>
        <StatusBadge status={insight.severity} />
      </div>

      <p className="text-xs text-[var(--text-secondary)] leading-relaxed">{insight.explanation}</p>

      <div className="text-[11px] px-2.5 py-1.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border)] text-[var(--text-secondary)]">
        <span className="font-medium text-[var(--text-primary)]">Evidence: </span>
        {insight.evidence}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5 text-xs">
        <span className="text-[var(--text-muted)]">{insight.recommended_action}</span>
        <Link
          href={insight.action_href}
          className="inline-flex items-center gap-1 font-medium text-[var(--accent-text)] hover:underline shrink-0"
        >
          Investigate <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}

