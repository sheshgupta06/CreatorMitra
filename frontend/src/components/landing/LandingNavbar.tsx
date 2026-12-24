"use client";

import {
  ArrowRight,
  ChevronDown,
  Home,
  Menu,
  X,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { BrandLogo } from "@/components/ui";
import { cn } from "@/lib/cn";

const FEATURE_DROPDOWN_ITEMS = [
  { label: "Instagram Connect", href: "/instagram-connect" },
  { label: "Profile Intelligence", href: "/profile-intelligence" },
  { label: "Content Analyzer", href: "/content-analyzer" },
  { label: "Performance Analytics", href: "/performance-analytics" },
  { label: "Audience Insights", href: "/audience-insights" },
  { label: "AI Growth Strategy", href: "/ai-growth-strategy" },
  { label: "AI Reel Studio", href: "/ai-reel-studio" },
  { label: "Content Calendar", href: "/content-calendar" },
  { label: "Creator Discovery", href: "/creator-discovery" },
  { label: "MCP Integration", href: "/mcp-integration" },
] as const;

const RESOURCE_DROPDOWN_ITEMS = [
  { label: "What is CreatorMitra?", href: "/#what-is-creatormitra" },
  { label: "All 10 Modules", href: "/#all-features" },
  { label: "Frequently Asked Questions", href: "/#faq" },
  { label: "MCP Developer Docs", href: "/mcp-integration" },
  { label: "Privacy & Terms", href: "/privacy" },
] as const;

export function LandingNavbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<"features" | "resources" | null>(null);
  const navRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (event: MouseEvent) => {
      if (navRef.current && !navRef.current.contains(event.target as Node)) {
        setOpenMenu(null);
      }
    };
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleEsc);
    };
  }, []);

  return (
    <header
      ref={navRef}
      className="sticky top-0 z-40 border-b border-[#EAE3FA]/90 bg-white/85 backdrop-blur-md"
    >
      <div className="mx-auto flex max-w-[1280px] items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        <Link href="/" className="shrink-0" aria-label="CreatorMitra Home">
          <BrandLogo />
        </Link>

        <nav
          aria-label="Primary public navigation"
          className="hidden items-center gap-1 lg:flex"
        >
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#F4EEFF] px-3.5 py-2 text-sm font-semibold text-[#6D28D9] transition hover:bg-[#ECE2FF]"
          >
            <Home className="h-3.5 w-3.5" aria-hidden="true" />
            Home
          </Link>

          <div className="relative">
            <button
              type="button"
              aria-expanded={openMenu === "features"}
              onClick={() =>
                setOpenMenu((prev) => (prev === "features" ? null : "features"))
              }
              className="inline-flex items-center gap-1 rounded-xl px-3.5 py-2 text-sm font-medium text-[#2A204C] transition hover:bg-[#FAF8FF] hover:text-[#6D28D9]"
            >
              Features
              <ChevronDown
                className={cn(
                  "h-3.5 w-3.5 transition-transform",
                  openMenu === "features" && "rotate-180"
                )}
                aria-hidden="true"
              />
            </button>

            {openMenu === "features" ? (
              <div className="absolute left-0 mt-2 grid w-[360px] grid-cols-2 gap-1 rounded-2xl border border-[#E5DDFB] bg-white p-2.5 shadow-[0_18px_40px_rgba(31,18,68,0.12)]">
                {FEATURE_DROPDOWN_ITEMS.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setOpenMenu(null)}
                    className="rounded-xl px-3 py-2 text-xs font-medium text-[#241B44] transition hover:bg-[#F5F1FF] hover:text-[#6D28D9]"
                  >
                    {item.label}
                  </Link>
                ))}
              </div>
            ) : null}
          </div>

          <Link
            href="/#how-it-works"
            className="rounded-xl px-3.5 py-2 text-sm font-medium text-[#2A204C] transition hover:bg-[#FAF8FF] hover:text-[#6D28D9]"
          >
            How It Works
          </Link>

          <Link
            href="/#pricing"
            className="rounded-xl px-3.5 py-2 text-sm font-medium text-[#2A204C] transition hover:bg-[#FAF8FF] hover:text-[#6D28D9]"
          >
            Pricing
          </Link>

          <div className="relative">
            <button
              type="button"
              aria-expanded={openMenu === "resources"}
              onClick={() =>
                setOpenMenu((prev) => (prev === "resources" ? null : "resources"))
              }
              className="inline-flex items-center gap-1 rounded-xl px-3.5 py-2 text-sm font-medium text-[#2A204C] transition hover:bg-[#FAF8FF] hover:text-[#6D28D9]"
            >
              Resources
              <ChevronDown
                className={cn(
                  "h-3.5 w-3.5 transition-transform",
                  openMenu === "resources" && "rotate-180"
                )}
                aria-hidden="true"
              />
            </button>

            {openMenu === "resources" ? (
              <div className="absolute left-0 mt-2 w-60 space-y-1 rounded-2xl border border-[#E5DDFB] bg-white p-2 shadow-[0_18px_40px_rgba(31,18,68,0.12)]">
                {RESOURCE_DROPDOWN_ITEMS.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setOpenMenu(null)}
                    className="block rounded-xl px-3 py-2 text-xs font-medium text-[#241B44] transition hover:bg-[#F5F1FF] hover:text-[#6D28D9]"
                  >
                    {item.label}
                  </Link>
                ))}
              </div>
            ) : null}
          </div>
        </nav>

        <div className="hidden items-center gap-2.5 lg:flex">
          <Link
            href="/login"
            className="rounded-xl border border-[#E3DCF8] bg-white px-4 py-2 text-sm font-semibold text-[#1E1638] transition hover:border-[#C4B5FD] hover:bg-[#FAF8FF]"
          >
            Login
          </Link>
          <Link
            href="/signup"
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#7C3AED] via-[#A855F7] to-[#EC4899] px-4 py-2 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(124,58,237,0.28)] transition hover:-translate-y-0.5 hover:opacity-95"
          >
            Get Started Free
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>

        <button
          type="button"
          aria-label={mobileOpen ? "Close menu" : "Open menu"}
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen((prev) => !prev)}
          className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[#E5DDFB] bg-white text-[#1E1638] lg:hidden"
        >
          {mobileOpen ? (
            <X className="h-5 w-5" aria-hidden="true" />
          ) : (
            <Menu className="h-5 w-5" aria-hidden="true" />
          )}
        </button>
      </div>

      {mobileOpen ? (
        <div className="border-t border-[#EAE3FA] bg-white px-4 py-4 lg:hidden">
          <nav aria-label="Mobile public navigation" className="space-y-1.5">
            <Link
              href="/"
              onClick={() => setMobileOpen(false)}
              className="block rounded-xl bg-[#F4EEFF] px-3 py-2.5 text-sm font-semibold text-[#6D28D9]"
            >
              Home
            </Link>
            <Link
              href="/#all-features"
              onClick={() => setMobileOpen(false)}
              className="block rounded-xl px-3 py-2.5 text-sm font-medium text-[#241B44] hover:bg-[#FAF8FF]"
            >
              Features (10 Modules)
            </Link>
            <Link
              href="/#how-it-works"
              onClick={() => setMobileOpen(false)}
              className="block rounded-xl px-3 py-2.5 text-sm font-medium text-[#241B44] hover:bg-[#FAF8FF]"
            >
              How It Works
            </Link>
            <Link
              href="/#pricing"
              onClick={() => setMobileOpen(false)}
              className="block rounded-xl px-3 py-2.5 text-sm font-medium text-[#241B44] hover:bg-[#FAF8FF]"
            >
              Pricing
            </Link>
            <Link
              href="/#faq"
              onClick={() => setMobileOpen(false)}
              className="block rounded-xl px-3 py-2.5 text-sm font-medium text-[#241B44] hover:bg-[#FAF8FF]"
            >
              Resources &amp; FAQ
            </Link>
            <div className="grid grid-cols-2 gap-2.5 pt-3">
              <Link
                href="/login"
                onClick={() => setMobileOpen(false)}
                className="inline-flex items-center justify-center rounded-xl border border-[#E3DCF8] px-4 py-2.5 text-sm font-semibold text-[#1E1638]"
              >
                Login
              </Link>
              <Link
                href="/signup"
                onClick={() => setMobileOpen(false)}
                className="inline-flex items-center justify-center rounded-xl bg-gradient-to-r from-[#7C3AED] to-[#EC4899] px-4 py-2.5 text-sm font-semibold text-white"
              >
                Get Started
              </Link>
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
