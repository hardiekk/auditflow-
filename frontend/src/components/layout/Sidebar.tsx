"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  Bell,
  BookOpen,
  Bot,
  Building2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock,
  Compass,
  DollarSign,
  FileBarChart,
  FileSearch,
  FlaskConical,
  Handshake,
  LayoutDashboard,
  Leaf,
  Link2,
  LogOut,
  Map as MapIcon,
  Moon,
  Package,
  Plug,
  Radio,
  Receipt,
  Route as RouteIcon,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  Thermometer,
  Timer,
  Truck,
  Wallet,
  X,
} from "lucide-react";
import type { UserProfile } from "@/lib/auth";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  roles?: string[];
}

interface NavGroup {
  id: string;
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    id: "overview",
    label: "OVERVIEW",
    items: [{ href: "/dashboard", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    id: "operations",
    label: "OPERATIONS",
    items: [
      { href: "/shipments", label: "Shipments", icon: Package },
      { href: "/control-tower", label: "Control Tower", icon: MapIcon },
      { href: "/routes", label: "Route Planning", icon: RouteIcon },
      { href: "/tracking", label: "Live Tracking", icon: Radio },
      { href: "/transport", label: "Transport & Fleet", icon: Truck },
      { href: "/warehouses", label: "Warehouses", icon: Building2 },
      { href: "/custody", label: "Chain of Custody", icon: Link2 },
      { href: "/timeline", label: "Shipment Timeline", icon: Clock },
      { href: "/collaborative-freight", label: "Collaborative Freight", icon: Handshake },
      { href: "/sustainability", label: "Sustainability & Returns", icon: Leaf },
    ],
  },
  {
    id: "intelligence",
    label: "INTELLIGENCE",
    items: [
      { href: "/documents", label: "Document Intelligence", icon: FileSearch },
      { href: "/findings", label: "Verification & Findings", icon: AlertTriangle },
      { href: "/risk", label: "Risk Intelligence", icon: ShieldAlert },
      { href: "/delays", label: "Delay Intelligence", icon: Timer },
      { href: "/expenses", label: "Expense Intelligence", icon: Receipt },
      { href: "/cargo-monitoring", label: "Cargo & IoT Monitoring", icon: Thermometer },
      { href: "/route-intelligence", label: "Route Intelligence", icon: Compass },
    ],
  },
  {
    id: "finance",
    label: "FINANCE",
    items: [
      { href: "/freight-audit", label: "Freight Audit", icon: DollarSign },
      { href: "/financial-closure", label: "Financial Closure", icon: Wallet },
      { href: "/reports", label: "Reports & Analytics", icon: FileBarChart },
    ],
  },
  {
    id: "automation",
    label: "AUTOMATION",
    items: [
      { href: "/copilot", label: "AI Copilot", icon: Sparkles },
      { href: "/workflows", label: "Workflows & Agents", icon: Bot },
      { href: "/notifications", label: "Notifications", icon: Bell },
    ],
  },
  {
    id: "administration",
    label: "ADMINISTRATION",
    items: [
      { href: "/integrations", label: "Integrations", icon: Plug, roles: ["org_admin"] },
      { href: "/rules", label: "Policies & Rules", icon: BookOpen },
      {
        href: "/research",
        label: "Research Eval",
        icon: FlaskConical,
        roles: ["org_admin", "compliance_reviewer", "auditor"],
      },
      {
        href: "/audit-logs",
        label: "Audit Logs",
        icon: ShieldCheck,
        roles: ["org_admin", "compliance_reviewer", "auditor"],
      },
      { href: "/settings", label: "Settings", icon: Settings },
      {
        href: "/system",
        label: "System Health",
        icon: Activity,
        roles: ["org_admin", "compliance_reviewer"],
      },
    ],
  },
];

export function Sidebar({
  user,
  collapsed,
  onToggleCollapse,
  dark,
  onToggleTheme,
  onSignOut,
  onCloseMobile,
  isMobile = false,
}: {
  user: UserProfile;
  collapsed: boolean;
  onToggleCollapse: () => void;
  dark: boolean;
  onToggleTheme: () => void;
  onSignOut: () => void;
  onCloseMobile?: () => void;
  isMobile?: boolean;
}) {
  const pathname = usePathname();
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    overview: true,
    operations: true,
    intelligence: true,
    finance: true,
    automation: true,
    administration: true,
  });

  const toggleGroup = (id: string) => {
    setOpenGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const effectiveCollapsed = !isMobile && collapsed;

  return (
    <div className="h-full flex flex-col bg-[var(--bg-sidebar)] text-[var(--text-sidebar)] border-r border-[var(--border)] select-none">
      {/* Brand Lockup */}
      <div className="h-16 px-4 border-b border-[var(--border)] flex items-center justify-between gap-2 shrink-0">
        <Link
          href="/dashboard"
          className="flex items-center gap-2.5 min-w-0"
          title="AuditFlow AI"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#3978E8] to-[#245FC2] flex items-center justify-center font-bold text-white text-sm shrink-0 shadow-xs">
            A
          </div>
          {!effectiveCollapsed && (
            <div className="min-w-0">
              <div className="font-bold tracking-tight text-sm text-[var(--text-primary)] leading-tight">
                AUDITFLOW AI
              </div>
              <div className="text-[11px] text-[var(--text-muted)] truncate">
                Supply Chain Intelligence
              </div>
            </div>
          )}
        </Link>

        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="p-1.5 rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-surface-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={effectiveCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={effectiveCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="p-1.5 rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-surface-secondary)] hover:text-[var(--text-primary)] transition-colors cursor-pointer"
          >
            {effectiveCollapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <ChevronLeft className="w-4 h-4" />
            )}
          </button>
        )}
      </div>

      {/* Organization Pill */}
      {!effectiveCollapsed && (
        <div className="px-4 py-2.5 border-b border-[var(--border)] bg-[var(--bg-surface-secondary)]/60">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            Workspace
          </div>
          <div className="text-xs font-semibold text-[var(--text-primary)] truncate mt-0.5">
            {user.organization.name}
          </div>
        </div>
      )}

      {/* Navigation Groups */}
      <nav aria-label="Primary navigation" className="flex-1 px-2.5 py-3 space-y-3 overflow-y-auto">
        {NAV_GROUPS.map((group) => {
          const visibleItems = group.items.filter(
            (it) => !it.roles || it.roles.includes(user.role)
          );
          if (visibleItems.length === 0) return null;
          const isOpen = openGroups[group.id] !== false;

          return (
            <div key={group.id} className="space-y-1">
              {!effectiveCollapsed && (
                <button
                  type="button"
                  onClick={() => toggleGroup(group.id)}
                  className="w-full flex items-center justify-between px-2.5 py-1 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors cursor-pointer"
                >
                  <span>{group.label}</span>
                  <ChevronDown
                    className={`w-3 h-3 transition-transform ${isOpen ? "" : "-rotate-90"}`}
                    aria-hidden="true"
                  />
                </button>
              )}

              {(effectiveCollapsed || isOpen) && (
                <div className="space-y-0.5">
                  {visibleItems.map((item) => {
                    const Icon = item.icon;
                    const active =
                      pathname === item.href ||
                      (item.href !== "/dashboard" && pathname.startsWith(item.href + "/"));
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        aria-current={active ? "page" : undefined}
                        title={effectiveCollapsed ? item.label : undefined}
                        className={`group flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-[13px] font-medium transition-colors ${
                          effectiveCollapsed ? "justify-center" : ""
                        } ${
                          active
                            ? "bg-[var(--brand-primary-soft)] text-[var(--accent-text)]"
                            : "text-[var(--text-secondary)] hover:bg-[var(--bg-sidebar-hover)] hover:text-[var(--text-primary)]"
                        }`}
                      >
                        <Icon
                          className={`w-4 h-4 shrink-0 ${
                            active
                              ? "text-[var(--accent-text)]"
                              : "text-[var(--text-muted)] group-hover:text-[var(--text-primary)]"
                          }`}
                          aria-hidden="true"
                        />
                        {!effectiveCollapsed && <span className="truncate">{item.label}</span>}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      {/* Bottom Theme & Profile Footer */}
      <div className="p-3 border-t border-[var(--border)] space-y-2.5 shrink-0">
        {!effectiveCollapsed && (
          <div className="px-1.5 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-xs font-semibold text-[var(--text-primary)] truncate">
                {user.full_name}
              </div>
              <div className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider">
                {user.role.replace(/_/g, " ")}
              </div>
            </div>
          </div>
        )}

        <div className={`flex items-center gap-2 ${effectiveCollapsed ? "flex-col" : ""}`}>
          <button
            onClick={onToggleTheme}
            type="button"
            aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
            title={dark ? "Light theme" : "Dark theme"}
            className="p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)] hover:bg-[var(--bg-surface-hover)] text-[var(--text-secondary)] transition-colors cursor-pointer"
          >
            {dark ? (
              <Sun className="w-4 h-4" aria-hidden="true" />
            ) : (
              <Moon className="w-4 h-4" aria-hidden="true" />
            )}
          </button>

          {!effectiveCollapsed ? (
            <button
              onClick={onSignOut}
              type="button"
              className="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)] hover:bg-[var(--bg-surface-hover)] text-xs font-medium text-[var(--text-primary)] transition-colors cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
              Sign out
            </button>
          ) : (
            <button
              onClick={onSignOut}
              type="button"
              aria-label="Sign out"
              title="Sign out"
              className="p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface-secondary)] hover:bg-[var(--bg-surface-hover)] text-[var(--text-secondary)] transition-colors cursor-pointer"
            >
              <LogOut className="w-4 h-4" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

