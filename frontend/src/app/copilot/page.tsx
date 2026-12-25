"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, MessageSquarePlus, Send, Sparkles, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Button, INPUT_CLASSES, PageHeader, SurfaceCard } from "@/components/ui/Primitives";
import { apiFetch } from "@/lib/api";

export default function CopilotWorkspacePage() {
  const qc = useQueryClient();
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [aiWarning, setAiWarning] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "Welcome to the AuditFlow AI Copilot Workspace! Ask questions in English, Hindi, or Hinglish about shipments, delays, verification findings, custody handovers, freight invoices, or general trade concepts.",
      links: [],
    },
  ]);

  const { data: conversations = [] } = useQuery({
    queryKey: ["copilot-workspace-convs"],
    queryFn: () => apiFetch<any[]>("/copilot/conversations"),
  });

  const sendMut = useMutation({
    mutationFn: (question: string) =>
      apiFetch<any>("/copilot/query", {
        method: "POST",
        body: JSON.stringify({
          question,
          conversation_id: conversationId ?? undefined,
          page_context: "/copilot",
        }),
      }),
    onSuccess: (res) => {
      setConversationId(res.conversation_id);
      setAiWarning(res.ai_status === "unavailable" ? res.ai_error || "AI unavailable." : null);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.answer,
          links: res.links || [],
          mode: res.mode,
        },
      ]);
      qc.invalidateQueries({ queryKey: ["copilot-workspace-convs"] });
    },
  });

  const loadConv = async (id: string) => {
    const detail = await apiFetch<any>(`/copilot/conversations/${id}`);
    setConversationId(detail.id);
    setMessages(detail.messages || []);
    setAiWarning(null);
  };

  const deleteConv = async (id: string) => {
    await apiFetch(`/copilot/conversations/${id}`, { method: "DELETE" });
    if (conversationId === id) {
      setConversationId(null);
      setMessages([messages[0]]);
    }
    qc.invalidateQueries({ queryKey: ["copilot-workspace-convs"] });
  };

  const submit = (raw: string) => {
    const q = raw.trim();
    if (!q || sendMut.isPending) return;
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", content: q }]);
    setInput("");
    sendMut.mutate(q);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="AI Copilot Workspace"
          description="Conversational Supply Chain Intelligence grounded in authorized workspace records."
          actions={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setConversationId(null);
                setAiWarning(null);
                setMessages([
                  {
                    id: "welcome-new",
                    role: "assistant",
                    content: "Started a fresh conversation. How can I assist you?",
                    links: [],
                  },
                ]);
              }}
            >
              <MessageSquarePlus className="w-3.5 h-3.5" />
              New Chat
            </Button>
          }
        />

        {aiWarning && (
          <div className="p-3 rounded-xl bg-[var(--status-review-bg)] border border-[var(--status-review-border)] text-xs text-[var(--status-review-text)] flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>
              <strong>AI Unavailable:</strong> {aiWarning}
            </span>
          </div>
        )}

        <div className="grid lg:grid-cols-4 gap-6">
          <SurfaceCard className="space-y-2 lg:col-span-1">
            <div className="text-xs font-semibold text-[var(--text-secondary)]">
              Conversations ({conversations.length})
            </div>
            <div className="space-y-1.5">
              {conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => loadConv(c.id)}
                  className={`flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg border text-xs cursor-pointer ${
                    c.id === conversationId
                      ? "bg-[var(--brand-primary-soft)] border-[var(--brand-primary)]"
                      : "border-[var(--border)] hover:bg-[var(--bg-surface-secondary)]"
                  }`}
                >
                  <span className="truncate font-medium text-[var(--text-primary)]">{c.title}</span>
                  <button
                    type="button"
                    aria-label="Delete conversation"
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteConv(c.id);
                    }}
                    className="text-[var(--text-muted)] hover:text-[var(--status-fail-text)]"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </SurfaceCard>

          <SurfaceCard className="lg:col-span-3 flex flex-col min-h-[480px]">
            <div className="flex-1 space-y-3 overflow-y-auto pr-1">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`p-3.5 rounded-xl text-xs space-y-2 ${
                    m.role === "user"
                      ? "bg-[var(--accent)] text-white ml-12"
                      : "bg-[var(--bg-surface-secondary)] border border-[var(--border)] mr-8"
                  }`}
                >
                  <div className="flex items-center gap-1.5 text-[10px] opacity-75 font-semibold uppercase">
                    {m.role === "assistant" && <Sparkles className="w-3 h-3" />}
                    {m.role === "assistant" ? m.mode || "AuditFlow Copilot" : "You"}
                  </div>
                  <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                  {m.links?.length > 0 && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {m.links.map((lk: any) => (
                        <Link
                          key={lk.href + lk.label}
                          href={lk.href}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[var(--bg-surface)] border border-[var(--border)] text-[var(--accent-text)] font-medium"
                        >
                          {lk.label}
                          <ArrowRight className="w-3 h-3" />
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                submit(input);
              }}
              className="pt-4 mt-4 border-t border-[var(--border)] flex gap-2"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask anything in English, Hindi, or Hinglish..."
                className={INPUT_CLASSES}
              />
              <Button type="submit" disabled={sendMut.isPending}>
                <Send className="w-4 h-4" />
                Send
              </Button>
            </form>
          </SurfaceCard>
        </div>
      </div>
    </AppShell>
  );
}

