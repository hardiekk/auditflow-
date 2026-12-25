"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  History,
  MessageSquarePlus,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";

interface CopilotLink {
  label: string;
  href: string;
}

interface CopilotMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  links?: CopilotLink[];
  note?: string;
  aiStatus?: string;
  aiError?: string | null;
}

interface CopilotQueryResponse {
  conversation_id: string;
  answer: string;
  intent: string;
  mode: string;
  ai_status: string;
  ai_error?: string | null;
  model_used?: string | null;
  token_usage?: {
    prompt_tokens?: number;
    completion_tokens?: number;
    total_tokens?: number;
  } | null;
  ai_authorized: boolean;
  configured_provider: string;
  context_shipment_id?: string | null;
  links: CopilotLink[];
}

interface ConversationSummary {
  id: string;
  title: string;
  last_intent: string | null;
  context_shipment_id: string | null;
  updated_at: string;
}

interface ConversationDetail {
  id: string;
  title: string;
  context_shipment_id: string | null;
  messages: Array<{
    id: string;
    role: "user" | "assistant";
    content: string;
    intent: string | null;
    mode: string | null;
    ai_status: string | null;
    links: CopilotLink[];
    created_at: string;
  }>;
}

const INITIAL_WELCOME: CopilotMessage = {
  id: "welcome",
  role: "assistant",
  text:
    "Hi! I'm **AuditFlow AI Copilot**. Ask me anything in English, Hindi, or Hinglish — from general logistics questions to delayed shipments, R1–R10 findings, documents, or custody handovers.",
};

const SUGGESTIONS = [
  "What can you do?",
  "Which shipments are delayed?",
  "Show open R1–R10 findings",
  "Any custody anomalies?",
];

function renderInlineFormatting(text: string): React.ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((tok, i) => {
    if (tok.startsWith("**") && tok.endsWith("**") && tok.length > 4) {
      return (
        <strong key={i} className="font-semibold text-[var(--text-primary)]">
          {tok.slice(2, -2)}
        </strong>
      );
    }
    if (tok.startsWith("`") && tok.endsWith("`") && tok.length > 2) {
      return (
        <code
          key={i}
          className="px-1 py-0.5 rounded bg-[var(--bg-surface)] border border-[var(--border)] text-[11px] font-mono"
        >
          {tok.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={i}>{tok}</React.Fragment>;
  });
}

function normalizeDisplayText(raw: string): string {
  const trimmed = raw.trim();
  if (trimmed.startsWith("{") && trimmed.endsWith("}")) {
    try {
      const parsed = JSON.parse(trimmed) as Record<string, unknown>;
      for (const key of ["response", "answer", "message", "reply", "summary", "text", "content"]) {
        if (typeof parsed[key] === "string" && (parsed[key] as string).trim()) {
          return (parsed[key] as string).trim();
        }
      }
    } catch {
      // keep trimmed text
    }
  }
  return trimmed;
}

function MarkdownMessage({ content }: { content: string }) {
  const normalized = normalizeDisplayText(content);
  const lines = normalized.split("\n");
  const blocks: React.ReactNode[] = [];
  let listItems: { ordered: boolean; text: string }[] = [];

  const flushList = (keyPrefix: string) => {
    if (listItems.length === 0) return;
    const isOrdered = listItems[0].ordered;
    const Tag = isOrdered ? "ol" : "ul";
    blocks.push(
      <Tag
        key={`${keyPrefix}-list-${blocks.length}`}
        className={`${isOrdered ? "list-decimal" : "list-disc"} pl-4 space-y-1 text-xs leading-relaxed`}
      >
        {listItems.map((item, idx) => (
          <li key={idx}>{renderInlineFormatting(item.text)}</li>
        ))}
      </Tag>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trimEnd();
    const trimmed = line.trim();

    if (!trimmed) {
      flushList(`b-${idx}`);
      return;
    }

    const unorderedMatch = trimmed.match(/^[-*•]\s+(.+)$/);
    const orderedMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (unorderedMatch) {
      if (listItems.length > 0 && listItems[0].ordered) flushList(`b-${idx}`);
      listItems.push({ ordered: false, text: unorderedMatch[1] });
      return;
    }
    if (orderedMatch) {
      if (listItems.length > 0 && !listItems[0].ordered) flushList(`b-${idx}`);
      listItems.push({ ordered: true, text: orderedMatch[1] });
      return;
    }

    flushList(`b-${idx}`);

    if (trimmed.startsWith("### ") || trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      const headingText = trimmed.replace(/^#{1,3}\s+/, "");
      blocks.push(
        <div key={`h-${idx}`} className="text-xs font-semibold text-[var(--text-primary)] pt-0.5">
          {renderInlineFormatting(headingText)}
        </div>
      );
      return;
    }

    if (trimmed.startsWith("> ")) {
      blocks.push(
        <div
          key={`q-${idx}`}
          className="border-l-2 border-[var(--status-review-border)] bg-[var(--status-review-bg)]/60 px-2.5 py-1.5 rounded-r text-[11px] text-[var(--text-secondary)]"
        >
          {renderInlineFormatting(trimmed.slice(2))}
        </div>
      );
      return;
    }

    blocks.push(
      <p key={`p-${idx}`} className="text-xs leading-relaxed">
        {renderInlineFormatting(trimmed)}
      </p>
    );
  });

  flushList("end");

  return <div className="space-y-1.5">{blocks}</div>;
}

export function AICopilotDrawer({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const [aiWarning, setAiWarning] = useState<string | null>(null);
  const [messages, setMessages] = useState<CopilotMessage[]>([INITIAL_WELCOME]);
  const endRef = useRef<HTMLDivElement | null>(null);

  const activeShipmentId = useMemo(() => {
    const match = pathname?.match(/^\/shipments\/([0-9a-fA-F-]{8,})(?:\/|$)/);
    if (!match || match[1] === "new" || match[1] === "compare") return undefined;
    return match[1];
  }, [pathname]);

  const historyQuery = useQuery({
    queryKey: ["copilot-conversations"],
    queryFn: () => apiFetch<ConversationSummary[]>("/copilot/conversations"),
    enabled: open && showHistory,
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, open]);

  const queryMut = useMutation({
    mutationFn: (question: string) =>
      apiFetch<CopilotQueryResponse>("/copilot/query", {
        method: "POST",
        body: JSON.stringify({
          question,
          conversation_id: conversationId ?? undefined,
          shipment_id: activeShipmentId,
          page_context: pathname || undefined,
        }),
      }),
    onSuccess: (res) => {
      setConversationId(res.conversation_id);
      if (res.ai_status === "unavailable") {
        setAiWarning(
          res.ai_error ||
            "OpenRouter AI is currently unavailable. Grounded workspace responses remain active."
        );
      } else {
        setAiWarning(null);
      }

      const noteParts: string[] = [];
      if (res.ai_status === "ok" && res.model_used) {
        noteParts.push(`OpenRouter • ${res.model_used}`);
      } else if (res.ai_status === "unavailable") {
        noteParts.push("AI unavailable • Grounded fallback");
      } else {
        noteParts.push("Deterministic grounded mode");
      }
      if (res.token_usage?.total_tokens) {
        noteParts.push(`${res.token_usage.total_tokens} tokens`);
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.answer,
          links: res.links,
          note: noteParts.join(" · "),
          aiStatus: res.ai_status,
          aiError: res.ai_error,
        },
      ]);
      queryClient.invalidateQueries({ queryKey: ["copilot-conversations"] });
    },
    onError: (err) => {
      const msg =
        err instanceof Error
          ? err.message
          : "Unable to reach AuditFlow AI Copilot right now.";
      setAiWarning(msg);
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          text: `Unable to complete your request: ${msg}`,
          aiStatus: "unavailable",
        },
      ]);
    },
  });

  const loadConversation = async (id: string) => {
    try {
      const detail = await apiFetch<ConversationDetail>(`/copilot/conversations/${id}`);
      setConversationId(detail.id);
      setMessages(
        detail.messages.length > 0
          ? detail.messages.map((m) => ({
              id: m.id,
              role: m.role,
              text: m.content,
              links: m.links,
              aiStatus: m.ai_status ?? undefined,
              note: m.mode
                ? m.mode.startsWith("openrouter:")
                  ? `OpenRouter • ${m.mode.replace("openrouter:", "")}`
                  : m.mode === "assistant_unavailable"
                  ? "AI unavailable"
                  : "Deterministic grounded mode"
                : undefined,
            }))
          : [INITIAL_WELCOME]
      );
      setAiWarning(null);
      setShowHistory(false);
    } catch {
      setAiWarning("Failed to load conversation history.");
    }
  };

  const handleDeleteConversation = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await apiFetch(`/copilot/conversations/${id}`, { method: "DELETE" });
      if (conversationId === id) {
        startNewChat();
      }
      queryClient.invalidateQueries({ queryKey: ["copilot-conversations"] });
    } catch {
      setAiWarning("Failed to delete conversation.");
    }
  };

  const startNewChat = () => {
    setConversationId(null);
    setMessages([INITIAL_WELCOME]);
    setAiWarning(null);
    setShowHistory(false);
  };

  if (!open) return null;

  const answerQuestion = (raw: string) => {
    const q = raw.trim();
    if (!q || queryMut.isPending) return;
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: q }]);
    setInput("");
    queryMut.mutate(q);
  };

  return (
    <aside
      aria-label="AuditFlow AI Assistant"
      className="fixed right-0 top-16 bottom-0 w-full sm:w-[420px] bg-[var(--bg-surface)] border-l border-[var(--border)] shadow-2xl z-40 flex flex-col"
    >
      <div className="px-4 py-3 border-b border-[var(--border)] flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-lg bg-[var(--brand-primary-soft)] text-[var(--accent-text)] flex items-center justify-center shrink-0">
            <Sparkles className="w-4 h-4" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="text-sm font-semibold text-[var(--text-primary)] truncate">
              AuditFlow AI Copilot
            </div>
            <div className="text-[11px] text-[var(--text-muted)] truncate">
              {activeShipmentId ? "Context: Active shipment" : "Conversational & grounded"}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={startNewChat}
            title="New conversation"
            aria-label="New conversation"
            className="p-1.5 rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-surface-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <MessageSquarePlus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => setShowHistory((v) => !v)}
            title="Conversation history"
            aria-label="Conversation history"
            className={`p-1.5 rounded-lg cursor-pointer ${
              showHistory
                ? "bg-[var(--brand-primary-soft)] text-[var(--accent-text)]"
                : "text-[var(--text-muted)] hover:bg-[var(--bg-surface-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <History className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close AI Assistant"
            className="p-1.5 rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-surface-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {aiWarning && (
        <div
          role="status"
          className="px-3 py-2 bg-[var(--status-review-bg)] border-b border-[var(--status-review-border)] flex items-start gap-2 text-[11px] text-[var(--status-review-text)]"
        >
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <strong>AI unavailable:</strong> {aiWarning}
          </span>
        </div>
      )}

      {showHistory ? (
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          <div className="text-xs font-semibold text-[var(--text-secondary)] px-1">
            Recent Conversations
          </div>
          {historyQuery.isLoading && (
            <div className="text-xs text-[var(--text-muted)] px-1 py-2">
              Loading conversations...
            </div>
          )}
          {!historyQuery.isLoading && (historyQuery.data?.length ?? 0) === 0 && (
            <div className="text-xs text-[var(--text-muted)] px-1 py-2">
              No saved conversations yet. Start chatting below!
            </div>
          )}
          {historyQuery.data?.map((conv) => (
            <div
              key={conv.id}
              onClick={() => loadConversation(conv.id)}
              className={`group flex items-center justify-between gap-2 px-3 py-2 rounded-lg border cursor-pointer transition-colors ${
                conv.id === conversationId
                  ? "bg-[var(--brand-primary-soft)] border-[var(--brand-primary)]"
                  : "bg-[var(--bg-surface-secondary)] border-[var(--border)] hover:border-[var(--brand-primary)]"
              }`}
            >
              <div className="min-w-0">
                <div className="text-xs font-medium text-[var(--text-primary)] truncate">
                  {conv.title}
                </div>
                <div className="text-[10px] text-[var(--text-muted)]">
                  {conv.last_intent || "general"} ·{" "}
                  {new Date(conv.updated_at).toLocaleDateString()}
                </div>
              </div>
              <button
                type="button"
                aria-label="Delete conversation"
                onClick={(e) => handleDeleteConversation(conv.id, e)}
                className="p-1 rounded text-[var(--text-muted)] hover:text-[var(--status-fail-text)] opacity-70 group-hover:opacity-100"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-xl p-3 text-xs space-y-2 ${
                m.role === "user"
                  ? "bg-[var(--accent)] text-white ml-8"
                  : "bg-[var(--bg-surface-secondary)] border border-[var(--border)] text-[var(--text-primary)] mr-3"
              }`}
            >
              {m.role === "user" ? (
                <p className="leading-relaxed whitespace-pre-wrap">{m.text}</p>
              ) : (
                <MarkdownMessage content={m.text} />
              )}
              {m.links && m.links.length > 0 && (
                <div className="space-y-1 pt-1">
                  {m.links.map((lk) => (
                    <Link
                      key={lk.href + lk.label}
                      href={lk.href}
                      className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border)] text-[var(--accent-text)] font-medium hover:border-[var(--brand-primary)]"
                    >
                      <span className="truncate">{lk.label}</span>
                      <ArrowRight className="w-3 h-3 shrink-0" />
                    </Link>
                  ))}
                </div>
              )}
              {m.note && (
                <div className="text-[10px] text-[var(--text-muted)] pt-1 border-t border-[var(--border)]">
                  {m.note}
                </div>
              )}
            </div>
          ))}
          {queryMut.isPending && (
            <div
              aria-live="polite"
              className="rounded-xl p-3 text-xs bg-[var(--bg-surface-secondary)] border border-[var(--border)] text-[var(--text-muted)] mr-4 flex items-center gap-2"
            >
              <span className="inline-flex gap-1" aria-hidden="true">
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--brand-primary)] animate-bounce" />
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--brand-primary)] animate-bounce [animation-delay:150ms]" />
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--brand-primary)] animate-bounce [animation-delay:300ms]" />
              </span>
              <span>Thinking & verifying context...</span>
            </div>
          )}
          <div ref={endRef} />
        </div>
      )}

      <div className="p-3 border-t border-[var(--border)] space-y-2 bg-[var(--bg-surface-secondary)]/50">
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => answerQuestion(s)}
              className="px-2 py-1 rounded-md border border-[var(--border)] bg-[var(--bg-surface)] text-[11px] text-[var(--text-secondary)] hover:border-[var(--brand-primary)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              {s}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            answerQuestion(input);
          }}
          className="flex items-center gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask naturally in English, Hindi, or Hinglish..."
            aria-label="Ask AI Assistant"
            className="flex-1 px-3 py-2 rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] text-xs text-[var(--text-primary)]"
          />
          <button
            type="submit"
            disabled={queryMut.isPending}
            aria-label="Send question"
            className="p-2 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white cursor-pointer disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </aside>
  );
}
