"use client";

import {
  Bell,
  ChevronDown,
  LogOut,
  Menu,
  Search,
  Shield,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";

import type { AuthenticatedUserSummary, UserRole } from "@/lib/auth-types";
import { cn } from "@/lib/cn";

export interface TopbarNotification {
  id: string;
  title: string;
  detail: string;
  tone: "info" | "success" | "warning";
}

interface TopbarProps {
  user: AuthenticatedUserSummary;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onOpenMobileMenu: () => void;
  onSignOut: (allDevices: boolean) => Promise<void>;
  busySignOut: boolean;
  notifications: TopbarNotification[];
}

const ROLE_LABELS: Record<UserRole, string> = {
  creator: "Creator",
  brand: "Brand / Marketer",
  admin: "Super Admin",
};

function getInitials(nameOrEmail: string): string {
  const cleaned = nameOrEmail.trim();
  if (!cleaned) {
    return "CM";
  }
  const parts = cleaned.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return cleaned.slice(0, 2).toUpperCase();
}

export function Topbar({
  user,
  searchQuery,
  onSearchChange,
  onOpenMobileMenu,
  onSignOut,
  busySignOut,
  notifications,
}: TopbarProps) {
  const searchInputRef = useRef<HTMLInputElement>(null);
  const notificationsRef = useRef<HTMLDivElement>(null);
  const accountRef = useRef<HTMLDivElement>(null);

  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);

  const displayName = user.display_name || user.email.split("@")[0] || "Creator";
  const initials = useMemo(() => getInitials(displayName), [displayName]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchInputRef.current?.focus();
      }
      if (event.key === "Escape") {
        setNotificationsOpen(false);
        setAccountOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  useEffect(() => {
    const handleOutsideClick = (event: MouseEvent) => {
      const target = event.target as Node;
      if (notificationsRef.current && !notificationsRef.current.contains(target)) {
        setNotificationsOpen(false);
      }
      if (accountRef.current && !accountRef.current.contains(target)) {
        setAccountOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  return (
    <header className="sticky top-0 z-20 border-b border-[#EAE5FB] bg-white/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <button
            type="button"
            aria-label="Open navigation menu"
            onClick={onOpenMobileMenu}
            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#E5DDFB] bg-white text-[#231942] shadow-xs transition hover:bg-[#F7F4FF] lg:hidden"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </button>

          <div className="relative flex w-full max-w-md items-center">
            <Search
              className="pointer-events-none absolute left-3.5 h-4 w-4 text-[#7E7699]"
              aria-hidden="true"
            />
            <input
              ref={searchInputRef}
              type="search"
              value={searchQuery}
              onChange={(event) => onSearchChange(event.target.value)}
              placeholder="Search creators, content, hashtags..."
              aria-label="Search creators, content, hashtags"
              className="h-10 w-full rounded-xl border border-[#E7E1FA] bg-[#FAF9FF] pl-10 pr-20 text-sm text-[#1E1638] placeholder:text-[#8E86A8] transition focus:border-[#8B5CF6] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/20"
            />
            {searchQuery ? (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => onSearchChange("")}
                className="absolute right-14 inline-flex h-6 w-6 items-center justify-center rounded-md text-[#7E7699] hover:bg-[#EDE9FE] hover:text-[#3B2667]"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            ) : null}
            <kbd className="pointer-events-none absolute right-2.5 hidden rounded-md border border-[#E3DCF8] bg-white px-2 py-0.5 font-sans text-[11px] font-medium text-[#6C638B] sm:inline-flex">
              Ctrl + K
            </kbd>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2.5 sm:gap-3.5">
          <div ref={notificationsRef} className="relative">
            <button
              type="button"
              aria-label="Notifications"
              aria-expanded={notificationsOpen}
              onClick={() => {
                setNotificationsOpen((prev) => !prev);
                setAccountOpen(false);
              }}
              className="relative inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[#EAE5FB] bg-white text-[#2C214D] transition hover:border-[#D3C7FA] hover:bg-[#F7F4FF]"
            >
              <Bell className="h-[18px] w-[18px]" aria-hidden="true" />
              {notifications.length > 0 ? (
                <span
                  aria-hidden="true"
                  className="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-[#EC4899] ring-2 ring-white"
                />
              ) : null}
            </button>

            {notificationsOpen ? (
              <div
                role="dialog"
                aria-label="Notifications panel"
                className="absolute right-0 mt-2 w-80 max-w-[90vw] rounded-2xl border border-[#E7E1FA] bg-white p-3.5 shadow-[0_18px_40px_rgba(31,18,68,0.12)]"
              >
                <div className="mb-2.5 flex items-center justify-between">
                  <p className="font-sans text-sm font-semibold text-[#1A1233]">Notifications</p>
                  <span className="rounded-full bg-[#F3EFFE] px-2 py-0.5 text-[11px] font-semibold text-[#6D28D9]">
                    {notifications.length}
                  </span>
                </div>
                {notifications.length === 0 ? (
                  <p className="rounded-xl bg-[#FAF8FF] p-3 text-xs text-[#6B6488]">
                    You&apos;re all caught up. Sync updates and strategy alerts will appear here.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {notifications.map((item) => (
                      <li
                        key={item.id}
                        className="rounded-xl border border-[#EFEBFB] bg-[#FCFBFF] p-2.5"
                      >
                        <div className="flex items-start gap-2">
                          <Sparkles
                            className={cn(
                              "mt-0.5 h-3.5 w-3.5 shrink-0",
                              item.tone === "success"
                                ? "text-emerald-600"
                                : item.tone === "warning"
                                  ? "text-amber-600"
                                  : "text-[#7C3AED]"
                            )}
                            aria-hidden="true"
                          />
                          <div className="min-w-0">
                            <p className="text-xs font-semibold text-[#1E1638]">{item.title}</p>
                            <p className="mt-0.5 text-[11px] leading-relaxed text-[#645C82]">
                              {item.detail}
                            </p>
                          </div>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ) : null}
          </div>

          <div ref={accountRef} className="relative">
            <button
              type="button"
              aria-label="Account menu"
              aria-expanded={accountOpen}
              onClick={() => {
                setAccountOpen((prev) => !prev);
                setNotificationsOpen(false);
              }}
              className="flex items-center gap-2.5 rounded-xl border border-transparent px-1.5 py-1 text-left transition hover:border-[#EAE5FB] hover:bg-[#FAF8FF]"
            >
              <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#6D28D9] text-xs font-bold text-white shadow-sm">
                {initials}
              </span>
              <div className="hidden min-w-0 sm:block">
                <p className="max-w-[140px] truncate text-sm font-semibold leading-tight text-[#1E1638]">
                  {displayName}
                </p>
                <p className="text-[11px] font-medium text-[#6C638B]">
                  {ROLE_LABELS[user.role]}
                </p>
              </div>
              <ChevronDown
                className="hidden h-4 w-4 text-[#7E7699] sm:block"
                aria-hidden="true"
              />
            </button>

            {accountOpen ? (
              <div
                role="menu"
                aria-label="User account actions"
                className="absolute right-0 mt-2 w-60 rounded-2xl border border-[#E7E1FA] bg-white p-2 shadow-[0_18px_40px_rgba(31,18,68,0.12)]"
              >
                <div className="border-b border-[#EFEBFB] px-3 py-2.5">
                  <p className="truncate text-sm font-semibold text-[#1A1233]">{displayName}</p>
                  <p className="truncate text-xs text-[#6B6488]">{user.email}</p>
                </div>
                <div className="py-1.5">
                  <Link
                    href="/settings/security"
                    onClick={() => setAccountOpen(false)}
                    className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-[#2C214D] transition hover:bg-[#F5F1FF]"
                  >
                    <Shield className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                    Security &amp; Account Settings
                  </Link>
                  {user.role === "admin" ? (
                    <Link
                      href="/admin"
                      onClick={() => setAccountOpen(false)}
                      className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-[#2C214D] transition hover:bg-[#F5F1FF]"
                    >
                      <ShieldCheck className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                      Admin Governance
                    </Link>
                  ) : null}
                </div>
                <div className="border-t border-[#EFEBFB] pt-1.5">
                  <button
                    type="button"
                    disabled={busySignOut}
                    onClick={() => void onSignOut(false)}
                    className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-[#2C214D] transition hover:bg-[#F5F1FF] disabled:opacity-60"
                  >
                    <LogOut className="h-3.5 w-3.5 text-[#6C638B]" aria-hidden="true" />
                    {busySignOut ? "Signing out..." : "Sign Out"}
                  </button>
                  <button
                    type="button"
                    disabled={busySignOut}
                    onClick={() => void onSignOut(true)}
                    className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-rose-700 transition hover:bg-rose-50 disabled:opacity-60"
                  >
                    <LogOut className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                    Sign Out All Devices
                  </button>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </header>
  );
}
