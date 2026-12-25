"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, CheckCircle2, Plug, RefreshCw, ShieldAlert } from "lucide-react";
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

function stateTone(state: string): string {
  if (state === "LIVE") return "pass";
  if (state === "SANDBOX" || state === "FALLBACK") return "review";
  if (state === "MISSING_CREDENTIALS") return "medium";
  return "fail";
}

export default function IntegrationsPage() {
  const qc = useQueryClient();
  const [providerKey, setProviderKey] = useState("gps_telematics");
  const [displayName, setDisplayName] = useState("");
  const [category, setCategory] = useState("telematics");
  const [endpointUrl, setEndpointUrl] = useState("");
  const [apiToken, setApiToken] = useState("");
  const [webhookSecret, setWebhookSecret] = useState("");
  const [sandboxMode, setSandboxMode] = useState(true);
  const [banner, setBanner] = useState<{ tone: "info" | "fail"; text: string } | null>(null);

  const { data } = useQuery({
    queryKey: ["integrations-hub"],
    queryFn: () => apiFetch<any>("/integrations"),
  });

  const { data: sysStatus } = useQuery({
    queryKey: ["system-status-integrations"],
    queryFn: () => apiFetch<any>("/system/status"),
  });

  const testBuiltinMut = useMutation({
    mutationFn: (key: string) =>
      apiFetch<any>(`/integrations/test-builtin/${key}`, { method: "POST" }),
    onSuccess: (res) => {
      setBanner({
        tone: res.connection_status === "LIVE" || res.connection_status === "FALLBACK" ? "info" : "fail",
        text: `${res.provider_key}: ${res.connection_status}${res.error ? ` — ${res.error}` : ""}`,
      });
      qc.invalidateQueries({ queryKey: ["integrations-hub"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Connection test failed." }),
  });

  const saveMut = useMutation({
    mutationFn: () =>
      apiFetch("/integrations", {
        method: "POST",
        body: JSON.stringify({
          provider_key: providerKey,
          display_name: displayName,
          category,
          endpoint_url: endpointUrl || null,
          api_token: apiToken || null,
          webhook_secret: webhookSecret || null,
          sandbox_mode: sandboxMode,
          is_configured: Boolean(apiToken || webhookSecret),
        }),
      }),
    onSuccess: () => {
      setDisplayName("");
      setApiToken("");
      setWebhookSecret("");
      setBanner({
        tone: "info",
        text: "Connector configuration saved (credentials masked/hashed server-side). Run Test Connection to verify.",
      });
      qc.invalidateQueries({ queryKey: ["integrations-hub"] });
    },
    onError: (e: any) => setBanner({ tone: "fail", text: e?.message || "Failed to save connector." }),
  });

  const testMut = useMutation({
    mutationFn: (id: string) => apiFetch<any>(`/integrations/${id}/test`, { method: "POST" }),
    onSuccess: (res) => {
      setBanner({
        tone: res.connection_status === "LIVE" || res.connection_status === "SANDBOX" ? "info" : "fail",
        text: `Connector test result: ${res.connection_status}${res.last_error ? ` — ${res.last_error}` : ""}`,
      });
      qc.invalidateQueries({ queryKey: ["integrations-hub"] });
    },
  });

  const builtins = data?.builtin_providers ?? [];
  const connectors = data?.connectors ?? [];
  const logs = data?.logs ?? [];
  const readiness = sysStatus?.production_readiness;

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Enterprise Integrations & Infrastructure Readiness"
          description="Manage AI, Mapping/Routing, GPS/Telematics, IoT, ERP, WMS, and Carrier API connectors. Live status is reported only after verified network probes."
        />

        {banner && <AlertBanner tone={banner.tone}>{banner.text}</AlertBanner>}

        {readiness && (
          <SurfaceCard className="space-y-2 text-xs">
            <SectionTitle>
              <span className="inline-flex items-center gap-2">
                <Activity className="w-4 h-4 text-[var(--brand-primary)]" />
                Runtime &amp; Infrastructure Health ({readiness.environment})
              </span>
            </SectionTitle>
            <div className="flex flex-wrap gap-3">
              <StatusBadge status="info" label={`DB: ${readiness.database_dialect.toUpperCase()}`} />
              <StatusBadge
                status={readiness.redis_configured ? "pass" : "review"}
                label={readiness.redis_configured ? "Redis Queue: Configured" : "Redis Queue: In-Process Fallback"}
              />
              <StatusBadge
                status={readiness.storage_writable ? "pass" : "fail"}
                label={readiness.storage_writable ? "Storage: Writable" : "Storage: Error"}
              />
            </div>
            {readiness.warnings?.length > 0 && (
              <div className="text-[11px] text-[var(--status-review-text)] space-y-0.5 pt-1">
                {readiness.warnings.map((w: string, idx: number) => (
                  <div key={idx}>• {w}</div>
                ))}
              </div>
            )}
          </SurfaceCard>
        )}

        <SurfaceCard>
          <SectionTitle>Core Platform Providers (Live Probe &amp; Fallback State)</SectionTitle>
          <div className="grid md:grid-cols-3 gap-3 text-xs">
            {builtins.map((b: any) => (
              <div
                key={b.provider_key}
                className="p-3.5 rounded-xl border border-[var(--border)] space-y-2 flex flex-col justify-between"
              >
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--text-primary)]">{b.display_name}</span>
                    <StatusBadge status={stateTone(b.connection_status)} label={b.connection_status} />
                  </div>
                  <div className="text-[var(--text-secondary)]">
                    Freshness: <span className="font-medium">{b.freshness}</span>
                    {b.last_tested_at && ` · Tested ${new Date(b.last_tested_at).toLocaleTimeString()}`}
                  </div>
                  {b.missing_requirements?.length > 0 && (
                    <div className="text-[11px] text-[var(--status-review-text)]">
                      Missing: {b.missing_requirements.join(", ")}
                    </div>
                  )}
                  {b.last_error && (
                    <div className="text-[11px] text-[var(--status-fail-text)]">{b.last_error}</div>
                  )}
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={testBuiltinMut.isPending}
                  onClick={() => testBuiltinMut.mutate(b.provider_key)}
                >
                  <RefreshCw className="w-3 h-3" />
                  Test Live Connection
                </Button>
              </div>
            ))}
          </div>
        </SurfaceCard>

        <SurfaceCard className="space-y-3">
          <SectionTitle>
            <span className="inline-flex items-center gap-2">
              <Plug className="w-4 h-4 text-[var(--brand-primary)]" />
              Configure External Connector (Telematics, IoT, ERP, WMS, Carrier)
            </span>
          </SectionTitle>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <select
              value={providerKey}
              onChange={(e) => setProviderKey(e.target.value)}
              aria-label="Provider"
              className={SELECT_CLASSES}
            >
              <option value="gps_telematics">GPS / Telematics Webhook</option>
              <option value="iot_platform">IoT Cold-Chain Platform</option>
              <option value="erp_sap_netsuite">ERP (SAP / NetSuite)</option>
              <option value="wms_provider">Warehouse Management (WMS)</option>
              <option value="carrier_tracking">Carrier Tracking API</option>
              <option value="transporter_api">Transporter Fleet API</option>
              <option value="accounting_erp">Accounting System</option>
            </select>
            <input
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Connector display name"
              className={INPUT_CLASSES}
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              aria-label="Category"
              className={SELECT_CLASSES}
            >
              <option value="telematics">Telematics / GPS</option>
              <option value="iot">IoT Sensors</option>
              <option value="erp">ERP</option>
              <option value="wms">WMS</option>
              <option value="carrier">Carrier API</option>
              <option value="transporter">Transporter API</option>
            </select>
            <input
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
              placeholder="HTTPS Endpoint URL (leave empty for webhook/sandbox)"
              className={INPUT_CLASSES}
            />
            <input
              value={apiToken}
              onChange={(e) => setApiToken(e.target.value)}
              type="password"
              placeholder="API Token / Bearer Key (never shown again)"
              className={INPUT_CLASSES}
            />
            <input
              value={webhookSecret}
              onChange={(e) => setWebhookSecret(e.target.value)}
              type="password"
              placeholder="Webhook HMAC Secret (stored hashed)"
              className={INPUT_CLASSES}
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={sandboxMode}
                onChange={(e) => setSandboxMode(e.target.checked)}
              />
              Allow SANDBOX mode when external credentials are missing
            </label>
            <Button size="sm" disabled={!displayName || saveMut.isPending} onClick={() => saveMut.mutate()}>
              Save Connector Configuration
            </Button>
          </div>
        </SurfaceCard>

        <div className="grid lg:grid-cols-2 gap-6">
          <SurfaceCard>
            <SectionTitle>Registered Connectors ({connectors.length})</SectionTitle>
            {connectors.length === 0 ? (
              <EmptyState title="No custom connectors registered yet" />
            ) : (
              <div className="space-y-2.5 text-xs">
                {connectors.map((c: any) => (
                  <div
                    key={c.id}
                    className="p-3 rounded-xl border border-[var(--border)] flex flex-wrap items-center justify-between gap-2"
                  >
                    <div className="space-y-0.5">
                      <div className="font-semibold text-[var(--text-primary)]">
                        {c.display_name} ({c.provider_key})
                        {c.credential_hint && (
                          <span className="ml-2 font-mono text-[11px] text-[var(--text-muted)]">
                            {c.credential_hint}
                          </span>
                        )}
                      </div>
                      <div className="text-[var(--text-secondary)]">
                        Freshness: {c.freshness}
                        {c.latency_ms !== null && c.latency_ms !== undefined ? ` · ${c.latency_ms}ms` : ""}
                        {c.last_error ? ` · ${c.last_error}` : c.endpoint_url ? ` · ${c.endpoint_url}` : ""}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={stateTone(c.connection_status)} label={c.connection_status} />
                      <Button size="sm" variant="secondary" onClick={() => testMut.mutate(c.id)}>
                        <RefreshCw className="w-3 h-3" />
                        Test
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SurfaceCard>

          <SurfaceCard>
            <SectionTitle>Integration Sync &amp; Error Logs ({logs.length})</SectionTitle>
            {logs.length === 0 ? (
              <EmptyState title="No integration events logged yet" />
            ) : (
              <div className="space-y-2 text-xs max-h-80 overflow-y-auto">
                {logs.map((l: any) => (
                  <div key={l.id} className="p-2.5 rounded-lg border border-[var(--border)] flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-medium text-[var(--text-primary)] truncate">
                        {l.status === "failed" ? (
                          <ShieldAlert className="w-3 h-3 inline mr-1 text-[var(--status-fail-text)]" />
                        ) : (
                          <CheckCircle2 className="w-3 h-3 inline mr-1 text-[var(--status-pass-text)]" />
                        )}
                        {l.event_type} · {l.payload_summary || l.error_message || "—"}
                      </div>
                      <div className="text-[11px] text-[var(--text-muted)]">
                        HMAC Valid: {l.signature_valid ? "Yes" : "No"} ·{" "}
                        {new Date(l.occurred_at).toLocaleString()}
                      </div>
                    </div>
                    <StatusBadge status={l.status} />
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
