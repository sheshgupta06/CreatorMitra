"use client";

import { Crown, HelpCircle, ShieldCheck, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { Button } from "@/components/ui";

import { Sidebar } from "./Sidebar";
import { Topbar, type TopbarNotification } from "./Topbar";

interface DashboardLayoutProps {
  children: ReactNode;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  notifications: TopbarNotification[];
}

export function DashboardLayout({
  children,
  searchQuery,
  onSearchChange,
  notifications,
}: DashboardLayoutProps) {
  const { user, logout, logoutAll } = useAuth();
  const router = useRouter();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [busySignOut, setBusySignOut] = useState(false);
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);
  const [helpModalOpen, setHelpModalOpen] = useState(false);

  if (!user) {
    return null;
  }

  const handleSignOut = async (allDevices: boolean) => {
    setBusySignOut(true);
    try {
      if (allDevices) {
        await logoutAll();
      } else {
        await logout();
      }
      router.replace("/login");
    } finally {
      setBusySignOut(false);
    }
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#F7F5FF] text-[#181232]">
      <div className="flex min-h-screen">
        <Sidebar
          userRole={user.role}
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
          onOpenUpgrade={() => setUpgradeModalOpen(true)}
          onOpenHelp={() => setHelpModalOpen(true)}
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar
            user={user}
            searchQuery={searchQuery}
            onSearchChange={onSearchChange}
            onOpenMobileMenu={() => setMobileMenuOpen(true)}
            onSignOut={handleSignOut}
            busySignOut={busySignOut}
            notifications={notifications}
          />

          <main
            id="main-content"
            className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-4 py-5 sm:px-6 lg:px-8"
          >
            {children}
          </main>
        </div>
      </div>

      {upgradeModalOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="CreatorMitra Pro overview"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#120726]/55 p-4 backdrop-blur-xs"
        >
          <div className="w-full max-w-md rounded-2xl border border-[#E5DDFB] bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#EC4899] via-[#A855F7] to-[#6366F1] text-white">
                <Crown className="h-5 w-5 text-amber-200" aria-hidden="true" />
              </div>
              <button
                type="button"
                aria-label="Close upgrade dialog"
                onClick={() => setUpgradeModalOpen(false)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#6C638B] hover:bg-[#F4F0FF]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <h2 className="mt-4 font-sans text-lg font-bold text-[#1A1233]">
              CreatorMitra Pro
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-[#5C5478]">
              Your workspace currently includes full access to Public Profile Import, Creator
              Intelligence, AI Growth Strategy, and AI Reel Studio. Billing tiers and expanded
              official Insights quotas will be enabled in a future release.
            </p>
            <div className="mt-5 flex flex-wrap justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setUpgradeModalOpen(false)}>
                Close
              </Button>
              <Link href="/growth-strategy" onClick={() => setUpgradeModalOpen(false)}>
                <Button variant="primary" size="sm">
                  Open AI Growth Strategy
                </Button>
              </Link>
            </div>
          </div>
        </div>
      ) : null}

      {helpModalOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Help and Support"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#120726]/55 p-4 backdrop-blur-xs"
        >
          <div className="w-full max-w-md rounded-2xl border border-[#E5DDFB] bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#F3EFFE] text-[#6D28D9]">
                <HelpCircle className="h-5 w-5" aria-hidden="true" />
              </div>
              <button
                type="button"
                aria-label="Close help dialog"
                onClick={() => setHelpModalOpen(false)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#6C638B] hover:bg-[#F4F0FF]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <h2 className="mt-4 font-sans text-lg font-bold text-[#1A1233]">
              Help &amp; Data Transparency
            </h2>
            <ul className="mt-3 space-y-2 text-xs leading-relaxed text-[#5C5478]">
              <li className="flex items-start gap-2 rounded-xl bg-[#FAF8FF] p-2.5">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#7C3AED]" aria-hidden="true" />
                <span>
                  <strong>Public Profile Import:</strong> Imports public Instagram metadata only. It
                  does not verify account ownership or grant official Meta Insights.
                </span>
              </li>
              <li className="flex items-start gap-2 rounded-xl bg-[#FAF8FF] p-2.5">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#7C3AED]" aria-hidden="true" />
                <span>
                  <strong>Real Metrics Only:</strong> Metrics or charts without backend data display
                  &ldquo;Data unavailable&rdquo; instead of simulated numbers.
                </span>
              </li>
            </ul>
            <div className="mt-5 flex justify-end gap-2">
              <Link href="/settings/security" onClick={() => setHelpModalOpen(false)}>
                <Button variant="outline" size="sm">
                  Account Security
                </Button>
              </Link>
              <Button variant="primary" size="sm" onClick={() => setHelpModalOpen(false)}>
                Got it
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
