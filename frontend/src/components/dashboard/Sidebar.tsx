"use client";

import {
  ArrowRight,
  BarChart2,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Compass,
  Cpu,
  Crown,
  HelpCircle,
  Home,
  Instagram,
  Layers,
  PlayCircle,
  Settings,
  ShieldCheck,
  Sparkles,
  User,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { BrandLogo } from "@/components/ui";
import type { UserRole } from "@/lib/auth-types";
import { cn } from "@/lib/cn";

export interface SidebarNavItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  roles?: readonly UserRole[];
  section: "primary" | "secondary";
}

export const DASHBOARD_SIDEBAR_ITEMS: readonly SidebarNavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    href: "/dashboard",
    icon: Home,
    section: "primary",
  },
  {
    id: "instagram-connect",
    label: "Instagram Connect",
    href: "/instagram-connect",
    icon: Instagram,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "profile-intelligence",
    label: "Profile Intelligence",
    href: "/profile-intelligence",
    icon: User,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "content-analyzer",
    label: "Content Analyzer",
    href: "/content-analyzer",
    icon: Layers,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "performance-analytics",
    label: "Performance Analytics",
    href: "/performance-analytics",
    icon: BarChart2,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "audience-insights",
    label: "Audience Insights",
    href: "/audience-insights",
    icon: Users,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "ai-growth-strategy",
    label: "AI Growth Strategy",
    href: "/ai-growth-strategy",
    icon: Sparkles,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "ai-reel-studio",
    label: "AI Reel Studio",
    href: "/ai-reel-studio",
    icon: PlayCircle,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "content-calendar",
    label: "Content Calendar",
    href: "/content-calendar",
    icon: Calendar,
    roles: ["creator", "brand", "admin"],
    section: "primary",
  },
  {
    id: "creator-discovery",
    label: "Creator Discovery",
    href: "/creator-discovery",
    icon: Compass,
    roles: ["creator", "brand", "admin"],
    section: "primary",
  },
  {
    id: "mcp-integration",
    label: "MCP Integration",
    href: "/mcp-integration",
    icon: Cpu,
    roles: ["creator", "admin"],
    section: "primary",
  },
  {
    id: "admin-governance",
    label: "Admin & Data Management",
    href: "/admin",
    icon: ShieldCheck,
    roles: ["admin"],
    section: "primary",
  },
  {
    id: "settings",
    label: "Settings",
    href: "/settings/security",
    icon: Settings,
    section: "secondary",
  },
  {
    id: "help-support",
    label: "Help & Support",
    href: "/dashboard#help-support",
    icon: HelpCircle,
    section: "secondary",
  },
];

interface SidebarProps {
  userRole: UserRole;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  onOpenUpgrade: () => void;
  onOpenHelp: () => void;
}

export function Sidebar({
  userRole,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  onOpenUpgrade,
  onOpenHelp,
}: SidebarProps) {
  const pathname = usePathname();

  const visibleItems = DASHBOARD_SIDEBAR_ITEMS.filter(
    (item) => !item.roles || item.roles.includes(userRole)
  );
  const primaryItems = visibleItems.filter((item) => item.section === "primary");
  const secondaryItems = visibleItems.filter((item) => item.section === "secondary");

  const renderNavLink = (item: SidebarNavItem, isMobileDrawer: boolean) => {
    const Icon = item.icon;
    const isExactDashboard = item.id === "dashboard" && pathname === "/dashboard";
    const isExactRoute =
      item.id !== "dashboard" &&
      !item.href.includes("#") &&
      pathname.startsWith(item.href) &&
      item.id !== "content-calendar";
    const isActive = isExactDashboard || isExactRoute;
    const isCollapsedDesktop = collapsed && !isMobileDrawer;

    if (item.id === "help-support") {
      return (
        <button
          key={item.id}
          type="button"
          title={isCollapsedDesktop ? item.label : undefined}
          onClick={() => {
            onOpenHelp();
            if (isMobileDrawer) {
              onCloseMobile();
            }
          }}
          className={cn(
            "group flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-[13.5px] font-medium transition-all duration-150",
            "text-[#D8CEF4] hover:bg-white/10 hover:text-white",
            isCollapsedDesktop && "justify-center px-2"
          )}
        >
          <Icon className="h-[18px] w-[18px] shrink-0 text-[#B8A5E3] group-hover:text-white" aria-hidden="true" />
          {!isCollapsedDesktop ? <span className="truncate">{item.label}</span> : null}
        </button>
      );
    }

    return (
      <Link
        key={item.id}
        href={item.href}
        title={isCollapsedDesktop ? item.label : undefined}
        onClick={() => {
          if (isMobileDrawer) {
            onCloseMobile();
          }
        }}
        className={cn(
          "group flex items-center gap-3 rounded-xl px-3 py-2 text-[13.5px] font-medium transition-all duration-150",
          isActive
            ? "bg-gradient-to-r from-[#8B5CF6] via-[#A855F7] to-[#EC4899] text-white shadow-[0_6px_18px_rgba(168,85,247,0.38)]"
            : "text-[#D8CEF4] hover:bg-white/10 hover:text-white",
          isCollapsedDesktop && "justify-center px-2"
        )}
      >
        <Icon
          className={cn(
            "h-[18px] w-[18px] shrink-0 transition-colors",
            isActive ? "text-white" : "text-[#B8A5E3] group-hover:text-white"
          )}
          aria-hidden="true"
        />
        {!isCollapsedDesktop ? <span className="truncate">{item.label}</span> : null}
      </Link>
    );
  };

  const renderSidebarBody = (isMobileDrawer: boolean) => {
    const isCollapsedDesktop = collapsed && !isMobileDrawer;

    return (
      <div
        className="flex h-full flex-col justify-between overflow-y-auto px-3.5 py-4 text-white"
        style={{
          background: "linear-gradient(180deg, #27124E 0%, #1C0B3A 56%, #130728 100%)",
        }}
      >
        <div className="space-y-4">
          <div
            className={cn(
              "flex items-center justify-between gap-2 px-1 pt-0.5",
              isCollapsedDesktop && "justify-center px-0"
            )}
          >
            <Link
              href="/dashboard"
              className={cn("flex items-center", isCollapsedDesktop && "justify-center")}
              aria-label="CreatorMitra Dashboard"
            >
              {isCollapsedDesktop ? (
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#833AB4] via-[#E1306C] to-[#F77737] text-sm font-bold text-white shadow-sm">
                  CM
                </span>
              ) : (
                <BrandLogo inverted />
              )}
            </Link>

            {isMobileDrawer ? (
              <button
                type="button"
                aria-label="Close navigation drawer"
                onClick={onCloseMobile}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-white/15 bg-white/10 text-white hover:bg-white/20"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : (
              <button
                type="button"
                aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                onClick={onToggleCollapse}
                className="hidden h-7 w-7 items-center justify-center rounded-lg border border-white/15 bg-white/5 text-[#D8CEF4] transition hover:bg-white/15 hover:text-white lg:inline-flex"
              >
                {collapsed ? (
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            )}
          </div>

          <nav aria-label="Dashboard primary navigation" className="space-y-1">
            {primaryItems.map((item) => renderNavLink(item, isMobileDrawer))}
          </nav>

          <div className="border-t border-white/10 pt-3">
            <nav aria-label="Dashboard secondary navigation" className="space-y-1">
              {secondaryItems.map((item) => renderNavLink(item, isMobileDrawer))}
            </nav>
          </div>
        </div>

        <div className="pt-4">
          {isCollapsedDesktop ? (
            <button
              type="button"
              onClick={onOpenUpgrade}
              title="Upgrade to Pro"
              aria-label="Upgrade to Pro"
              className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-[#EC4899] via-[#A855F7] to-[#6366F1] text-white shadow-lg transition hover:scale-105"
            >
              <Crown className="h-5 w-5 text-amber-200" aria-hidden="true" />
            </button>
          ) : (
            <div
              className="relative overflow-hidden rounded-2xl p-4 shadow-[0_12px_28px_rgba(10,4,24,0.45)]"
              style={{
                background:
                  "linear-gradient(135deg, #EC4899 0%, #A855F7 55%, #6366F1 100%)",
              }}
            >
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -right-6 -top-6 h-20 w-20 rounded-full bg-white/15 blur-xl"
              />
              <div className="mb-2 inline-flex h-8 w-8 items-center justify-center rounded-xl bg-white/20 backdrop-blur-sm">
                <Crown className="h-4 w-4 text-amber-200" aria-hidden="true" />
              </div>
              <p className="font-sans text-sm font-bold text-white">Upgrade to Pro</p>
              <p className="mt-1 text-xs leading-relaxed text-white/90">
                Unlock advanced analytics, AI tools and more.
              </p>
              <button
                type="button"
                onClick={onOpenUpgrade}
                className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-white px-3 py-2 text-xs font-semibold text-[#5B21B6] shadow-sm transition hover:bg-purple-50"
              >
                Upgrade Now
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <>
      <aside
        aria-label="Desktop sidebar"
        className={cn(
          "hidden shrink-0 transition-all duration-200 lg:block",
          collapsed ? "w-[80px]" : "w-[258px]"
        )}
      >
        <div
          className={cn(
            "fixed inset-y-0 left-0 z-30 border-r border-[#341A66] transition-all duration-200",
            collapsed ? "w-[80px]" : "w-[258px]"
          )}
        >
          {renderSidebarBody(false)}
        </div>
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#120726]/55 backdrop-blur-xs"
            aria-hidden="true"
            onClick={onCloseMobile}
          />
          <aside
            aria-label="Mobile navigation drawer"
            className="relative z-10 h-full w-[272px] max-w-[85vw] shadow-2xl"
          >
            {renderSidebarBody(true)}
          </aside>
        </div>
      ) : null}
    </>
  );
}
