import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  FileSearch,
  Link2,
  ShieldCheck,
  Sparkles,
  Truck,
} from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)] flex flex-col">
      <header className="border-b border-[var(--border)] bg-[var(--bg-surface)] sticky top-0 z-20">
        <div className="px-6 py-4 flex items-center justify-between max-w-6xl w-full mx-auto">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#3978E8] to-[#245FC2] flex items-center justify-center font-bold text-white text-sm shadow-xs">
              A
            </div>
            <div>
              <div className="font-bold text-sm tracking-tight text-[var(--text-primary)] leading-tight">
                AUDITFLOW AI
              </div>
              <div className="text-[11px] text-[var(--text-muted)]">
                Supply Chain Intelligence
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="px-3.5 py-2 text-sm font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] rounded-lg hover:bg-[var(--bg-surface-secondary)] transition-colors"
            >
              Sign In
            </Link>
            <Link
              href="/register"
              className="px-4 py-2 text-sm font-medium rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white transition-colors shadow-xs"
            >
              Create Workspace
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-14 sm:py-20">
        <div className="max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[var(--accent-subtle)] border border-[var(--accent-subtle-border)] text-xs text-[var(--accent-text)] font-medium">
            <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
            From Manual Operations to Intelligent Logistics
          </div>
          <h1 className="text-3xl sm:text-5xl font-semibold tracking-tight leading-tight text-[var(--text-primary)]">
            Unified Supply Chain &amp; Logistics Intelligence Platform
          </h1>
          <p className="text-base sm:text-lg text-[var(--text-secondary)] leading-relaxed">
            Explainable Cross-Document Compliance Verification for Trade Teams — connecting
            documents, shipments, chain of custody, delivery timelines, and deterministic R1–R10
            verification in one auditable workspace.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] font-medium text-sm text-white transition-colors shadow-xs"
            >
              Get Started <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
            <Link
              href="/login"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] hover:bg-[var(--bg-surface-secondary)] font-medium text-sm text-[var(--text-primary)] transition-colors"
            >
              Sign In to Organization
            </Link>
          </div>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5 mt-14">
          <div className="p-5 rounded-xl bg-[var(--bg-surface)] border border-[var(--border)] shadow-[0_1px_3px_rgba(24,34,48,0.04)] space-y-2.5">
            <FileSearch className="w-5 h-5 text-[var(--accent-text)]" aria-hidden="true" />
            <h2 className="font-semibold text-sm text-[var(--text-primary)]">
              Document Intelligence &amp; OCR
            </h2>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              Extracts invoices, packing lists, B/Ls, and certificates with page-level provenance
              and evidence verification.
            </p>
          </div>
          <div className="p-5 rounded-xl bg-[var(--bg-surface)] border border-[var(--border)] shadow-[0_1px_3px_rgba(24,34,48,0.04)] space-y-2.5">
            <CheckCircle2 className="w-5 h-5 text-[var(--status-pass-text)]" aria-hidden="true" />
            <h2 className="font-semibold text-sm text-[var(--text-primary)]">
              10 Deterministic Rules (R1–R10)
            </h2>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              Reproducible PASS / FAIL / REVIEW evaluations across quantity, weight, origin, HS
              format, parties, and chronology.
            </p>
          </div>
          <div className="p-5 rounded-xl bg-[var(--bg-surface)] border border-[var(--border)] shadow-[0_1px_3px_rgba(24,34,48,0.04)] space-y-2.5">
            <Link2 className="w-5 h-5 text-[var(--accent-text)]" aria-hidden="true" />
            <h2 className="font-semibold text-sm text-[var(--text-primary)]">
              Chain of Custody &amp; Timeline
            </h2>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              Tracks every sender-to-receiver handover, proof of receipt, quantity check, and
              operational milestone.
            </p>
          </div>
          <div className="p-5 rounded-xl bg-[var(--bg-surface)] border border-[var(--border)] shadow-[0_1px_3px_rgba(24,34,48,0.04)] space-y-2.5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-[var(--status-review-text)]" aria-hidden="true" />
              <Truck className="w-4 h-4 text-[var(--text-muted)]" aria-hidden="true" />
            </div>
            <h2 className="font-semibold text-sm text-[var(--text-primary)]">
              Human-in-the-Loop &amp; Audit Trail
            </h2>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              Side-by-side document comparison, review decisions, AI Assistant, and PDF/CSV/JSON
              audit exports.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
