"use client";

import React, { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Sidebar } from "./layout/Sidebar";
import { Topbar } from "./layout/Topbar";
import { AICopilotDrawer } from "./layout/AICopilotDrawer";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [dark, setDark] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [copilotOpen, setCopilotOpen] = useState(false);

  useEffect(() => {
    const savedTheme =
      typeof window !== "undefined" ? localStorage.getItem("auditflow_theme") : null;
    const isDark = savedTheme === "dark";
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);

    const savedCollapsed =
      typeof window !== "undefined" ? localStorage.getItem("auditflow_sidebar_collapsed") : null;
    if (savedCollapsed === "1") setCollapsed(true);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    if (typeof window !== "undefined") {
      localStorage.setItem("auditflow_theme", next ? "dark" : "light");
    }
    document.documentElement.classList.toggle("dark", next);
  };

  const toggleCollapse = () => {
    const next = !collapsed;
    setCollapsed(next);
    if (typeof window !== "undefined") {
      localStorage.setItem("auditflow_sidebar_collapsed", next ? "1" : "0");
    }
  };

  const handleSignOut = async () => {
    await logout();
    router.push("/login");
  };

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg-app)]">
        <div className="text-sm text-[var(--text-muted)]">Loading AuditFlow AI workspace...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg-app)] text-[var(--text-primary)]">
      {/* Desktop Sticky Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-all duration-200 ${
          collapsed ? "w-[68px]" : "w-[244px]"
        }`}
      >
        <Sidebar
          user={user}
          collapsed={collapsed}
          onToggleCollapse={toggleCollapse}
          dark={dark}
          onToggleTheme={toggleTheme}
          onSignOut={handleSignOut}
        />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-slate-950/50"
            aria-hidden="true"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-64 max-w-[82vw] h-full z-10">
            <Sidebar
              user={user}
              collapsed={false}
              onToggleCollapse={toggleCollapse}
              dark={dark}
              onToggleTheme={toggleTheme}
              onSignOut={handleSignOut}
              onCloseMobile={() => setMobileOpen(false)}
              isMobile
            />
          </aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          user={user}
          onOpenMobileMenu={() => setMobileOpen(true)}
          onToggleCopilot={() => setCopilotOpen((v) => !v)}
          copilotOpen={copilotOpen}
        />
        <main className="flex-1 p-4 sm:p-6 overflow-x-hidden max-w-[1600px] w-full mx-auto">
          {children}
        </main>
      </div>

      <AICopilotDrawer open={copilotOpen} onClose={() => setCopilotOpen(false)} />
    </div>
  );
}
