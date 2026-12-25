"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { ActivityTimeline } from "@/components/ui/ActivityTimeline";
import { EmptyState, PageHeader, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function TimelinePage() {
  const { data: events = [], isLoading } = useQuery({
    queryKey: ["org-timeline"],
    queryFn: () => apiFetch<any[]>("/timeline?limit=80"),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Delivery & Shipment Timeline"
          description="Chronological stream of bookings, document verifications, custody handovers, and delivery milestones across your organization."
        />

        <SurfaceCard>
          {isLoading ? (
            <div className="text-sm text-[var(--text-muted)]">Loading timeline events...</div>
          ) : events.length === 0 ? (
            <EmptyState
              title="No shipment events yet"
              description="Create a shipment or record operational milestones to populate the timeline."
            />
          ) : (
            <div className="space-y-4">
              {events.map((ev) => (
                <div
                  key={ev.id}
                  className="p-3.5 rounded-xl border border-[var(--border)] bg-[var(--bg-surface-secondary)]/40"
                >
                  <div className="mb-2 flex items-center justify-between text-xs">
                    <Link
                      href={`/shipments/${ev.shipment_id}?tab=timeline`}
                      className="font-semibold text-[var(--accent-text)] hover:underline"
                    >
                      {ev.shipment_reference}
                    </Link>
                  </div>
                  <ActivityTimeline events={[ev]} />
                </div>
              ))}
            </div>
          )}
        </SurfaceCard>
      </div>
    </AppShell>
  );
}

