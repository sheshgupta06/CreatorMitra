"use client";

import { LogOut, Menu, Shield, ShieldCheck, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { Badge, BrandLogo, Button } from "@/components/ui";
import { getNavigationForRole } from "@/lib/auth-navigation";
import type { UserRole } from "@/lib/auth-types";
import { cn } from "@/lib/cn";

const ROLE_LABELS: Record<UserRole, string> = {
  creator: "Creator",
  brand: "Brand / Marketer",
  admin: "Super Admin",
};

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout, logoutAll } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [busyAction, setBusyAction] = useState<"logout" | "logoutAll" | null>(null);

  if (!user) {
    return null;
  }

  const navItems = getNavigationForRole(user.role);

  const handleSignOut = async (allDevices: boolean) => {
    setBusyAction(allDevices ? "logoutAll" : "logout");
    try {
      if (allDevices) {
        await logoutAll();
      } else {
        await logout();
      }
      router.replace("/login");
    } finally {
      setBusyAction(null);
    }
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between gap-6">
      <div className="space-y-5">
        <div className="rounded-xl border border-borderSubtle bg-surface p-3.5">
          <div className="flex items-center justify-between gap-2">
            <Badge tone={user.role === "admin" ? "info" : "neutral"}>
              {ROLE_LABELS[user.role]}
            </Badge>
            <Badge tone={user.is_email_verified ? "success" : "warning"}>
              {user.is_email_verified ? "Verified" : "Unverified"}
            </Badge>
          </div>
          <p className="mt-2 truncate text-sm font-semibold text-ink-primary">
            {user.display_name || user.email}
          </p>
          <p className="truncate text-xs text-ink-muted">{user.email}</p>
        </div>

        <nav aria-label="Role navigation" className="space-y-1">
          <p className="px-2.5 pb-1 text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Blueprint Modules
          </p>
          {navItems.map((item) => {
            const isActive =
              item.href === pathname ||
              (item.href === "/dashboard" && pathname === "/dashboard");
            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={() => setMobileMenuOpen(false)}
                className={cn(
                  "flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition",
                  isActive
                    ? "bg-brand-gradient text-white shadow-sm"
                    : "text-ink-secondary hover:bg-muted hover:text-ink-primary"
                )}
              >
                <span className="truncate">
                  {item.moduleNumber}. {item.label}
                </span>
                {item.status === "planned" ? (
                  <span
                    className={cn(
                      "ml-2 shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase",
                      isActive ? "bg-white/20 text-white" : "bg-muted text-ink-muted"
                    )}
                  >
                    Soon
                  </span>
                ) : null}
              </Link>
            );
          })}
        </nav>

        <div className="space-y-1 border-t border-borderSubtle pt-3">
          <Link
            href="/settings/security"
            onClick={() => setMobileMenuOpen(false)}
            className={cn(
              "flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition",
              pathname === "/settings/security"
                ? "bg-brand-gradient text-white shadow-sm"
                : "text-ink-secondary hover:bg-muted hover:text-ink-primary"
            )}
          >
            <Shield className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Account Security &amp; Linking</span>
          </Link>
          {user.role === "admin" ? (
            <Link
              href="/admin"
              onClick={() => setMobileMenuOpen(false)}
              className={cn(
                "flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition",
                pathname === "/admin"
                  ? "bg-brand-gradient text-white shadow-sm"
                  : "text-ink-secondary hover:bg-muted hover:text-ink-primary"
              )}
            >
              <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Admin Governance</span>
            </Link>
          ) : null}
        </div>
      </div>

      <div className="space-y-2 border-t border-borderSubtle pt-4">
        <Button
          variant="outline"
          size="sm"
          className="w-full justify-start"
          disabled={busyAction !== null}
          onClick={() => void handleSignOut(false)}
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          {busyAction === "logout" ? "Signing out..." : "Sign Out"}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          className="w-full justify-start text-xs text-rose-700 hover:bg-rose-50 hover:text-rose-800"
          disabled={busyAction !== null}
          onClick={() => void handleSignOut(true)}
        >
          {busyAction === "logoutAll" ? "Revoking sessions..." : "Sign Out All Devices"}
        </Button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-surface flex flex-col">
      <div
        className="h-1 w-full shrink-0"
        style={{ backgroundImage: "var(--cm-gradient-accent)" }}
        aria-hidden="true"
      />

      <header className="sticky top-0 z-30 border-b border-borderSubtle bg-canvas">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-borderSubtle text-ink-primary hover:bg-muted lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <Link href="/dashboard">
              <BrandLogo />
            </Link>
          </div>

          <div className="flex items-center gap-2">
            <Badge tone="neutral" className="hidden sm:inline-flex">
              {ROLE_LABELS[user.role]}
            </Badge>
            <Button
              variant="outline"
              size="sm"
              disabled={busyAction !== null}
              onClick={() => void handleSignOut(false)}
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Sign Out</span>
            </Button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6 lg:px-8">
        <aside className="hidden w-72 shrink-0 rounded-xl border border-borderSubtle bg-canvas p-4 shadow-card lg:block">
          {sidebarContent}
        </aside>

        {mobileMenuOpen ? (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div
              className="fixed inset-0 bg-slate-900/40"
              aria-hidden="true"
              onClick={() => setMobileMenuOpen(false)}
            />
            <aside
              aria-label="Mobile navigation drawer"
              className="relative z-50 h-full w-72 max-w-[85vw] overflow-y-auto bg-canvas p-4 shadow-xl"
            >
              <div className="mb-4 flex items-center justify-between border-b border-borderSubtle pb-3">
                <BrandLogo />
                <button
                  type="button"
                  aria-label="Close navigation menu"
                  onClick={() => setMobileMenuOpen(false)}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-borderSubtle text-ink-primary hover:bg-muted"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
              {sidebarContent}
            </aside>
          </div>
        ) : null}

        <main id="main-content" className="min-w-0 flex-1 space-y-6">
          {children}
        </main>
      </div>
    </div>
  );
}
