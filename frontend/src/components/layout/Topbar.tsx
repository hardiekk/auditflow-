"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  HelpCircle,
  Menu,
  Plus,
  Search,
  Settings,
  Sparkles,
  User,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { UserProfile } from "@/lib/auth";
import { StatusBadge } from "@/components/ui/StatusBadge";

interface SearchResult {
  shipments: { id: string; reference_number: string; subtitle: string; status: string; href: string }[];
  documents: { id: string; title: string; subtitle: string; status: string; href: string }[];
  transporters: { id: string; title: string; subtitle: string; href: string }[];
  findings: { id: string; title: string; subtitle: string; status: string; href: string }[];
}

export function Topbar({
  user,
  onOpenMobileMenu,
  onToggleCopilot,
  copilotOpen,
}: {
  user: UserProfile;
  onOpenMobileMenu: () => void;
  onToggleCopilot: () => void;
  copilotOpen: boolean;
}) {
  const router = useRouter();
  const qc = useQueryClient();
  const [query, setQuery] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const searchBoxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("auditflow_recent_searches");
      if (saved) setRecentSearches(JSON.parse(saved));
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (searchBoxRef.current && !searchBoxRef.current.contains(e.target as Node)) {
        setSearchFocused(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const trimmed = query.trim();
  const { data: searchResults } = useQuery({
    queryKey: ["global-search", trimmed],
    queryFn: () => apiFetch<SearchResult>(`/search?q=${encodeURIComponent(trimmed)}`),
    enabled: trimmed.length >= 2,
  });

  const { data: notifData } = useQuery({
    queryKey: ["notifications-summary"],
    queryFn: () =>
      apiFetch<{ unread_count: number; items: any[] }>("/notifications?limit=8"),
    refetchInterval: 30_000,
  });

  const markReadMut = useMutation({
    mutationFn: (id: string) => apiFetch(`/notifications/${id}/read`, { method: "PATCH" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications-summary"] }),
  });

  const markAllMut = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications-summary"] }),
  });

  const saveRecentSearch = (term: string) => {
    const next = [term, ...recentSearches.filter((t) => t !== term)].slice(0, 5);
    setRecentSearches(next);
    try {
      localStorage.setItem("auditflow_recent_searches", JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const navigateSearchResult = (href: string) => {
    if (trimmed) saveRecentSearch(trimmed);
    setSearchFocused(false);
    router.push(href);
  };

  const unreadCount = notifData?.unread_count ?? 0;
  const totalSearchHits =
    (searchResults?.shipments.length || 0) +
    (searchResults?.documents.length || 0) +
    (searchResults?.transporters.length || 0) +
    (searchResults?.findings.length || 0);

  return (
    <header className="sticky top-0 z-30 h-16 border-b border-[var(--border)] bg-[var(--bg-surface)] px-4 sm:px-6 flex items-center justify-between gap-3">
      {/* Left: Mobile Menu + Global Search */}
      <div className="flex items-center gap-3 flex-1 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="lg:hidden p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:bg-[var(--bg-surface-secondary)] cursor-pointer"
        >
          <Menu className="w-4 h-4" aria-hidden="true" />
        </button>

        <div ref={searchBoxRef} className="relative w-full max-w-md">
          <Search
            className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onFocus={() => setSearchFocused(true)}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search shipments, documents, customers, findings..."
            aria-label="Global search"
            className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:bg-[var(--bg-surface)] transition-colors"
          />

          {searchFocused && (trimmed.length >= 2 || recentSearches.length > 0) && (
            <div className="absolute left-0 right-0 mt-1.5 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-lg p-2 z-50 max-h-96 overflow-y-auto">
              {trimmed.length < 2 ? (
                <div className="space-y-1">
                  <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                    Recent Searches
                  </div>
                  {recentSearches.map((term) => (
                    <button
                      key={term}
                      type="button"
                      onClick={() => setQuery(term)}
                      className="w-full text-left px-2.5 py-1.5 rounded-lg text-xs text-[var(--text-secondary)] hover:bg-[var(--bg-surface-secondary)] cursor-pointer"
                    >
                      {term}
                    </button>
                  ))}
                </div>
              ) : totalSearchHits === 0 ? (
                <div className="p-4 text-xs text-center text-[var(--text-muted)]">
                  No matches found for &ldquo;{trimmed}&rdquo;
                </div>
              ) : (
                <div className="space-y-2 text-xs">
                  {searchResults?.shipments.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => navigateSearchResult(s.href)}
                      className="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-left cursor-pointer"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold text-[var(--text-primary)]">
                          {s.reference_number}
                        </div>
                        <div className="text-[var(--text-muted)] truncate">{s.subtitle}</div>
                      </div>
                      <StatusBadge status={s.status} showIcon={false} />
                    </button>
                  ))}
                  {searchResults?.documents.map((d) => (
                    <button
                      key={d.id}
                      type="button"
                      onClick={() => navigateSearchResult(d.href)}
                      className="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-left cursor-pointer"
                    >
                      <div className="min-w-0">
                        <div className="font-medium text-[var(--text-primary)] truncate">
                          {d.title}
                        </div>
                        <div className="text-[var(--text-muted)] truncate">{d.subtitle}</div>
                      </div>
                      <StatusBadge status={d.status} showIcon={false} />
                    </button>
                  ))}
                  {searchResults?.findings.map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => navigateSearchResult(f.href)}
                      className="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-left cursor-pointer"
                    >
                      <div className="min-w-0">
                        <div className="font-medium text-[var(--text-primary)] truncate">
                          {f.title}
                        </div>
                        <div className="text-[var(--text-muted)] truncate">{f.subtitle}</div>
                      </div>
                      <StatusBadge status={f.status} showIcon={false} />
                    </button>
                  ))}
                  {searchResults?.transporters.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => navigateSearchResult(t.href)}
                      className="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg hover:bg-[var(--bg-surface-secondary)] text-left cursor-pointer"
                    >
                      <div className="min-w-0">
                        <div className="font-medium text-[var(--text-primary)] truncate">
                          {t.title}
                        </div>
                        <div className="text-[var(--text-muted)] truncate">{t.subtitle}</div>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Right: Context Pills, Notifications, AI Assistant, New Shipment */}
      <div className="flex items-center gap-2 shrink-0">
        <span
          className="hidden xl:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--status-pass-bg)] border border-[var(--status-pass-border)] text-[11px] font-medium text-[var(--status-pass-text)]"
          title="Connected to live backend database"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-[var(--status-pass-solid)]" />
          Live Data
        </span>

        <span className="hidden md:inline-flex items-center px-2.5 py-1 rounded-full bg-[var(--bg-surface-secondary)] border border-[var(--border)] text-xs font-medium text-[var(--text-secondary)]">
          {user.organization.country_code} · {user.organization.is_demo ? "Sandbox" : "Workspace"}
        </span>

        {/* Notifications */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setNotifOpen((v) => !v);
              setHelpOpen(false);
              setProfileOpen(false);
            }}
            aria-label="Notifications"
            className="relative p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] hover:bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)] cursor-pointer"
          >
            <Bell className="w-4 h-4" aria-hidden="true" />
            {unreadCount > 0 && (
              <span className="absolute -top-1 -right-1 min-w-4 h-4 px-1 rounded-full bg-[var(--chart-danger)] text-white text-[10px] font-semibold flex items-center justify-center">
                {unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-xl p-3 z-50 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-[var(--text-primary)]">
                  Notifications ({unreadCount} unread)
                </span>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={() => markAllMut.mutate()}
                    className="text-[11px] font-medium text-[var(--accent-text)] hover:underline cursor-pointer"
                  >
                    Mark all read
                  </button>
                )}
              </div>
              <div className="max-h-64 overflow-y-auto space-y-1.5">
                {!notifData || notifData.items.length === 0 ? (
                  <div className="py-6 text-center text-xs text-[var(--text-muted)]">
                    No notifications yet
                  </div>
                ) : (
                  notifData.items.map((n) => (
                    <div
                      key={n.id}
                      className={`p-2.5 rounded-lg border text-xs ${
                        n.is_read
                          ? "border-[var(--border)] bg-[var(--bg-surface)]"
                          : "border-[var(--accent-subtle-border)] bg-[var(--brand-primary-soft)]/50"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <Link
                          href={n.link || "/notifications"}
                          onClick={() => {
                            if (!n.is_read) markReadMut.mutate(n.id);
                            setNotifOpen(false);
                          }}
                          className="font-medium text-[var(--text-primary)] hover:underline"
                        >
                          {n.title}
                        </Link>
                      </div>
                      <p className="text-[var(--text-secondary)] mt-0.5">{n.message}</p>
                    </div>
                  ))
                )}
              </div>
              <Link
                href="/notifications"
                onClick={() => setNotifOpen(false)}
                className="block text-center text-xs font-medium text-[var(--accent-text)] hover:underline pt-1 border-t border-[var(--border)]"
              >
                View all notifications
              </Link>
            </div>
          )}
        </div>

        {/* Help */}
        <div className="relative hidden sm:block">
          <button
            type="button"
            onClick={() => {
              setHelpOpen((v) => !v);
              setNotifOpen(false);
              setProfileOpen(false);
            }}
            aria-label="Help and verification guide"
            className="p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] hover:bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)] cursor-pointer"
          >
            <HelpCircle className="w-4 h-4" aria-hidden="true" />
          </button>
          {helpOpen && (
            <div className="absolute right-0 mt-2 w-72 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-xl p-4 z-50 text-xs space-y-2">
              <div className="font-semibold text-[var(--text-primary)]">
                AuditFlow AI Workflow Guide
              </div>
              <p className="text-[var(--text-secondary)] leading-relaxed">
                1. Create a shipment · 2. Upload commercial invoice, packing list, B/L &amp;
                certificate · 3. Run R1–R10 verification · 4. Record custody handovers &amp; resolve
                findings.
              </p>
              <Link
                href="/rules"
                onClick={() => setHelpOpen(false)}
                className="inline-block font-medium text-[var(--accent-text)] hover:underline"
              >
                Explore R1–R10 Rule Catalogue →
              </Link>
            </div>
          )}
        </div>

        <Link
          href="/settings"
          aria-label="Settings"
          className="hidden sm:inline-flex p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] hover:bg-[var(--bg-surface-secondary)] text-[var(--text-secondary)]"
        >
          <Settings className="w-4 h-4" aria-hidden="true" />
        </Link>

        {/* Contextual AI Assistant Button */}
        <button
          type="button"
          onClick={onToggleCopilot}
          aria-expanded={copilotOpen}
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors cursor-pointer ${
            copilotOpen
              ? "bg-[var(--brand-primary)] border-[var(--brand-primary)] text-white"
              : "bg-[var(--brand-primary-soft)] border-[var(--accent-subtle-border)] text-[var(--accent-text)] hover:bg-[var(--brand-primary)] hover:text-white"
          }`}
        >
          <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden md:inline">AI Assistant</span>
        </button>

        {/* Profile quick link */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setProfileOpen((v) => !v);
              setNotifOpen(false);
              setHelpOpen(false);
            }}
            aria-label="User profile menu"
            className="w-8 h-8 rounded-full bg-[var(--brand-primary-soft)] border border-[var(--accent-subtle-border)] text-[var(--accent-text)] flex items-center justify-center font-semibold text-xs cursor-pointer"
          >
            {user.full_name.slice(0, 1).toUpperCase()}
          </button>
          {profileOpen && (
            <div className="absolute right-0 mt-2 w-60 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-xl p-3 z-50 text-xs space-y-2">
              <div className="flex items-center gap-2 pb-2 border-b border-[var(--border)]">
                <User className="w-4 h-4 text-[var(--text-muted)]" />
                <div className="min-w-0">
                  <div className="font-semibold text-[var(--text-primary)] truncate">
                    {user.full_name}
                  </div>
                  <div className="text-[var(--text-muted)] truncate">{user.email}</div>
                </div>
              </div>
              <div className="text-[var(--text-secondary)]">
                Role: <span className="font-medium uppercase">{user.role.replace(/_/g, " ")}</span>
              </div>
              <Link
                href="/settings"
                onClick={() => setProfileOpen(false)}
                className="block font-medium text-[var(--accent-text)] hover:underline"
              >
                Workspace Settings →
              </Link>
            </div>
          )}
        </div>

        {(user.role === "org_admin" || user.role === "trade_operator") && (
          <Link
            href="/shipments/new"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white text-xs font-medium transition-colors shadow-xs"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            <span className="hidden sm:inline">New Shipment</span>
          </Link>
        )}
      </div>
    </header>
  );
}

