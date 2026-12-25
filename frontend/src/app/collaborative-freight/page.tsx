"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Handshake, PackageCheck, Plus, Share2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { AlertBanner, StatusBadge } from "@/components/ui/StatusBadge";
import {
  Button,
  EmptyState,
  INPUT_CLASSES,
  PageHeader,
  SELECT_CLASSES,
  SectionTitle,
  SurfaceCard,
} from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function CollaborativeFreightPage() {
  const qc = useQueryClient();
  const [msg, setMsg] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  // Partner form
  const [pName, setPName] = useState("");
  const [pType, setPType] = useState("carrier");
  const [pEmail, setPEmail] = useState("");
  const [pScope, setPScope] = useState("milestones_only");

  // Share form
  const [sharePartnerId, setSharePartnerId] = useState("");
  const [shareShipId, setShareShipId] = useState("");

  // Marketplace listing form
  const [lstTitle, setLstTitle] = useState("");
  const [lstOrigin, setLstOrigin] = useState("");
  const [lstDest, setLstDest] = useState("");
  const [lstWeight, setLstWeight] = useState("1500");
  const [lstBudget, setLstBudget] = useState("900");

  // Quote form
  const [qListingId, setQListingId] = useState("");
  const [qCarrier, setQCarrier] = useState("");
  const [qAmount, setQAmount] = useState("850");
  const [qDays, setQDays] = useState("3");

  const { data: collab } = useQuery({
    queryKey: ["collab-overview"],
    queryFn: () => apiFetch<any>("/collaborative-freight/overview"),
  });
  const { data: market } = useQuery({
    queryKey: ["marketplace-listings"],
    queryFn: () => apiFetch<any>("/marketplace/listings"),
  });
  const { data: shipmentsData } = useQuery({
    queryKey: ["shipments-mini-collab"],
    queryFn: () => apiFetch<{ items: any[] }>("/shipments?page_size=50"),
  });

  const addPartnerMut = useMutation({
    mutationFn: () =>
      apiFetch("/collaborative-freight/partners", {
        method: "POST",
        body: JSON.stringify({
          partner_org_name: pName,
          partner_type: pType,
          contact_email: pEmail,
          access_scope: pScope,
        }),
      }),
    onSuccess: () => {
      setPName("");
      setPEmail("");
      setMsg({ tone: "info", text: "Partner connected with tenant-isolated visibility permissions." });
      qc.invalidateQueries({ queryKey: ["collab-overview"] });
    },
    onError: (e: any) => setMsg({ tone: "fail", text: e?.message || "Failed to add partner." }),
  });

  const shareMut = useMutation({
    mutationFn: () =>
      apiFetch("/collaborative-freight/shares", {
        method: "POST",
        body: JSON.stringify({
          partner_id: sharePartnerId,
          shipment_id: shareShipId,
          shared_fields_scope: "milestones_and_docs",
        }),
      }),
    onSuccess: () => {
      setMsg({ tone: "info", text: "Shipment visibility shared cleanly." });
      qc.invalidateQueries({ queryKey: ["collab-overview"] });
    },
  });

  const createListingMut = useMutation({
    mutationFn: () =>
      apiFetch("/marketplace/listings", {
        method: "POST",
        body: JSON.stringify({
          title: lstTitle,
          origin: lstOrigin,
          destination: lstDest,
          weight_kg: Number(lstWeight),
          target_budget: Number(lstBudget),
        }),
      }),
    onSuccess: () => {
      setLstTitle("");
      setLstOrigin("");
      setLstDest("");
      setMsg({ tone: "info", text: "Freight requirement published to marketplace." });
      qc.invalidateQueries({ queryKey: ["marketplace-listings"] });
    },
  });

  const quoteMut = useMutation({
    mutationFn: () =>
      apiFetch(`/marketplace/listings/${qListingId}/quotes`, {
        method: "POST",
        body: JSON.stringify({
          transporter_name: qCarrier,
          quoted_amount: Number(qAmount),
          transit_days: Number(qDays),
        }),
      }),
    onSuccess: () => {
      setQCarrier("");
      qc.invalidateQueries({ queryKey: ["marketplace-listings"] });
    },
  });

  const bookMut = useMutation({
    mutationFn: (quoteId: string) => apiFetch(`/marketplace/quotes/${quoteId}/book`, { method: "POST" }),
    onSuccess: () => {
      setMsg({ tone: "info", text: "Carrier booking confirmed and audited." });
      qc.invalidateQueries({ queryKey: ["marketplace-listings"] });
    },
  });

  const partners = collab?.partners ?? [];
  const shares = collab?.shared_shipments ?? [];
  const listings = market?.listings ?? [];
  const bookings = market?.bookings ?? [];
  const shipments = shipmentsData?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Collaborative Freight & Marketplace"
          description="Coordinate multi-carrier partners with strict organization isolation, share permitted milestones, and match capacity via freight quotes & bookings."
        />

        {msg && <AlertBanner tone={msg.tone}>{msg.text}</AlertBanner>}

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle>
              <span className="inline-flex items-center gap-2">
                <Handshake className="w-4 h-4 text-[var(--brand-primary)]" />
                Connect Logistics Partner
              </span>
            </SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <input
                value={pName}
                onChange={(e) => setPName(e.target.value)}
                placeholder="Partner organization name"
                className={INPUT_CLASSES}
              />
              <input
                value={pEmail}
                onChange={(e) => setPEmail(e.target.value)}
                placeholder="partner@example.com"
                className={INPUT_CLASSES}
              />
              <select value={pType} onChange={(e) => setPType(e.target.value)} aria-label="Partner type" className={SELECT_CLASSES}>
                <option value="carrier">Carrier</option>
                <option value="warehouse">Warehouse Operator</option>
                <option value="broker">Customs Broker</option>
                <option value="shipper">Shipper / Supplier</option>
              </select>
              <select value={pScope} onChange={(e) => setPScope(e.target.value)} aria-label="Access scope" className={SELECT_CLASSES}>
                <option value="milestones_only">Milestones Only</option>
                <option value="milestones_and_docs">Milestones + Permitted Docs</option>
                <option value="full_collaboration">Full Exception Collaboration</option>
              </select>
            </div>
            <Button size="sm" disabled={!pName || !pEmail || addPartnerMut.isPending} onClick={() => addPartnerMut.mutate()}>
              <Plus className="w-3.5 h-3.5" />
              Add Partner
            </Button>

            <div className="pt-3 border-t border-[var(--border)] space-y-2 text-xs">
              <div className="font-semibold text-[var(--text-secondary)] flex items-center gap-1.5">
                <Share2 className="w-3.5 h-3.5" />
                Share Permitted Shipment
              </div>
              <div className="grid sm:grid-cols-2 gap-2">
                <select value={sharePartnerId} onChange={(e) => setSharePartnerId(e.target.value)} aria-label="Select partner" className={SELECT_CLASSES}>
                  <option value="">Select partner...</option>
                  {partners.map((p: any) => (
                    <option key={p.id} value={p.id}>
                      {p.partner_org_name}
                    </option>
                  ))}
                </select>
                <select value={shareShipId} onChange={(e) => setShareShipId(e.target.value)} aria-label="Select shipment" className={SELECT_CLASSES}>
                  <option value="">Select shipment...</option>
                  {shipments.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.reference_number}
                    </option>
                  ))}
                </select>
              </div>
              <Button size="sm" variant="secondary" disabled={!sharePartnerId || !shareShipId} onClick={() => shareMut.mutate()}>
                Grant Scoped Access
              </Button>
            </div>
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>
              <span className="inline-flex items-center gap-2">
                <PackageCheck className="w-4 h-4 text-[var(--brand-primary)]" />
                Freight Marketplace &amp; Quotes
              </span>
            </SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <input
                value={lstTitle}
                onChange={(e) => setLstTitle(e.target.value)}
                placeholder="Load title (e.g. FCL Electronics Pune-Mumbai)"
                className={`${INPUT_CLASSES} sm:col-span-2`}
              />
              <input value={lstOrigin} onChange={(e) => setLstOrigin(e.target.value)} placeholder="Origin" className={INPUT_CLASSES} />
              <input value={lstDest} onChange={(e) => setLstDest(e.target.value)} placeholder="Destination" className={INPUT_CLASSES} />
              <input value={lstWeight} onChange={(e) => setLstWeight(e.target.value)} type="number" placeholder="Weight (kg)" className={INPUT_CLASSES} />
              <input value={lstBudget} onChange={(e) => setLstBudget(e.target.value)} type="number" placeholder="Target budget ($)" className={INPUT_CLASSES} />
            </div>
            <Button size="sm" disabled={!lstTitle || !lstOrigin || !lstDest} onClick={() => createListingMut.mutate()}>
              Publish Freight Requirement
            </Button>

            <div className="pt-3 border-t border-[var(--border)] space-y-2 text-xs">
              <div className="font-semibold text-[var(--text-secondary)]">Submit Carrier Quote</div>
              <div className="grid sm:grid-cols-4 gap-2">
                <select value={qListingId} onChange={(e) => setQListingId(e.target.value)} aria-label="Listing" className={SELECT_CLASSES}>
                  <option value="">Listing...</option>
                  {listings.map((l: any) => (
                    <option key={l.id} value={l.id}>
                      {l.title}
                    </option>
                  ))}
                </select>
                <input value={qCarrier} onChange={(e) => setQCarrier(e.target.value)} placeholder="Carrier" className={INPUT_CLASSES} />
                <input value={qAmount} onChange={(e) => setQAmount(e.target.value)} type="number" placeholder="Quote ($)" className={INPUT_CLASSES} />
                <input value={qDays} onChange={(e) => setQDays(e.target.value)} type="number" placeholder="Days" className={INPUT_CLASSES} />
              </div>
              <Button size="sm" variant="secondary" disabled={!qListingId || !qCarrier} onClick={() => quoteMut.mutate()}>
                Submit Quote
              </Button>
            </div>
          </SurfaceCard>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard className="space-y-3">
            <SectionTitle>Shared Visibility Log ({shares.length})</SectionTitle>
            {shares.length === 0 ? (
              <EmptyState title="No partner shares configured" />
            ) : (
              <div className="space-y-2 text-xs">
                {shares.map((sh: any) => (
                  <div key={sh.id} className="p-3 rounded-lg border border-[var(--border)] flex justify-between">
                    <span>
                      <strong>{sh.shipment_reference}</strong> → {sh.partner_name}
                    </span>
                    <StatusBadge status="info" label={sh.shared_fields_scope} />
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard className="space-y-3">
            <SectionTitle>Active Listings &amp; Bookings ({bookings.length} booked)</SectionTitle>
            {listings.length === 0 ? (
              <EmptyState title="No marketplace listings yet" />
            ) : (
              <div className="space-y-3 text-xs">
                {listings.map((l: any) => (
                  <div key={l.id} className="p-3 rounded-xl border border-[var(--border)] space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[var(--text-primary)]">
                        {l.title} ({l.origin} → {l.destination})
                      </span>
                      <StatusBadge status={l.status} />
                    </div>
                    {l.quotes?.map((q: any) => (
                      <div key={q.id} className="flex items-center justify-between bg-[var(--bg-surface-secondary)] px-2.5 py-1.5 rounded">
                        <span>
                          {q.transporter_name} · {q.currency} {q.quoted_amount} · {q.transit_days}d
                        </span>
                        {l.status !== "booked" ? (
                          <Button size="sm" variant="secondary" onClick={() => bookMut.mutate(q.id)}>
                            Book Carrier
                          </Button>
                        ) : (
                          <StatusBadge status={q.status} />
                        )}
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>
        </div>
      </div>
    </AppShell>
  );
}

