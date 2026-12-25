"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Button, EmptyState, PageHeader, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function NotificationsPage() {
  const qc = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["notifications-list", unreadOnly],
    queryFn: () =>
      apiFetch<{ unread_count: number; items: any[] }>(
        `/notifications?unread_only=${unreadOnly}&limit=100`
      ),
  });

  const markOne = useMutation({
    mutationFn: (id: string) => apiFetch(`/notifications/${id}/read`, { method: "PATCH" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications-list"] });
      qc.invalidateQueries({ queryKey: ["notifications-summary"] });
    },
  });

  const markAll = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications-list"] });
      qc.invalidateQueries({ queryKey: ["notifications-summary"] });
    },
  });

  const items = data?.items || [];

  return (
    <AppShell>
      <div className="max-w-4xl space-y-6">
        <PageHeader
          title="Notifications"
          description="Operational alerts, verification outcomes, and review notifications."
          actions={
            <div className="flex items-center gap-2">
              <Button
                variant={unreadOnly ? "primary" : "secondary"}
                size="sm"
                onClick={() => setUnreadOnly((v) => !v)}
              >
                {unreadOnly ? "Showing Unread" : "Filter Unread"}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => markAll.mutate()}>
                <CheckCheck className="w-3.5 h-3.5" />
                Mark All Read
              </Button>
            </div>
          }
        />

        <SurfaceCard>
          {isLoading ? (
            <div className="text-sm text-[var(--text-muted)]">Loading notifications...</div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={<Bell className="w-7 h-7" />}
              title="No notifications"
              description="Verification exceptions, delays, and workflow events appear here."
            />
          ) : (
            <div className="space-y-2.5">
              {items.map((n) => (
                <div
                  key={n.id}
                  className={`p-4 rounded-xl border flex flex-wrap items-start justify-between gap-3 ${
                    n.is_read
                      ? "border-[var(--border)] bg-[var(--bg-surface)]"
                      : "border-[var(--accent-subtle-border)] bg-[var(--brand-primary-soft)]/40"
                  }`}
                >
                  <div className="space-y-1">
                    <div className="font-semibold text-sm text-[var(--text-primary)]">{n.title}</div>
                    <p className="text-xs text-[var(--text-secondary)]">{n.message}</p>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      {new Date(n.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {n.link && (
                      <Link
                        href={n.link}
                        className="text-xs font-medium text-[var(--accent-text)] hover:underline"
                      >
                        Open →
                      </Link>
                    )}
                    {!n.is_read && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => markOne.mutate(n.id)}
                      >
                        Mark read
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>
      </div>
    </AppShell>
  );
}

