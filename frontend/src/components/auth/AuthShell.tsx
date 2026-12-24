import Link from "next/link";
import type { ReactNode } from "react";
import {
  BarChart3,
  Clapperboard,
  Play,
  Rocket,
  Sparkles,
  TrendingUp,
  UserCheck,
} from "lucide-react";

import { BrandLogo } from "@/components/ui";

const HERO_FEATURES = [
  {
    icon: UserCheck,
    title: "Profile Intelligence",
    subtitle: "Deep profile analysis",
  },
  {
    icon: BarChart3,
    title: "Content Analyzer",
    subtitle: "Understand what works",
  },
  {
    icon: Clapperboard,
    title: "AI Reel Studio",
    subtitle: "Scripts, hooks & scenes",
  },
  {
    icon: Rocket,
    title: "Growth Strategy",
    subtitle: "Personalized AI insights",
  },
] as const;

export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-[#f5f2fc]">
      <main
        id="main-content"
        className="grid min-h-screen lg:grid-cols-[1.15fr_.85fr]"
      >
        {/* Left Branded Creator Showcase Hero (matches split-screen reference layout) */}
        <section className="relative hidden overflow-hidden bg-[#16072d] px-10 py-9 text-white lg:flex lg:flex-col lg:justify-between xl:px-14 xl:py-11">
          {/* Rich purple -> magenta glowing layered backdrop */}
          <div
            className="absolute inset-0"
            aria-hidden="true"
            style={{
              background:
                "radial-gradient(circle at 18% 15%, rgba(131,58,180,.52), transparent 40%), radial-gradient(circle at 72% 28%, rgba(225,48,108,.36), transparent 42%), radial-gradient(circle at 38% 92%, rgba(168,85,247,.42), transparent 46%), linear-gradient(140deg, #120426 0%, #2b0c50 52%, #180633 100%)",
            }}
          />

          {/* Subtle curved transition wave edge blending into right light panel */}
          <svg
            viewBox="0 0 120 800"
            preserveAspectRatio="none"
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 right-0 h-full w-20 text-[#f5f2fc]"
          >
            <path
              d="M120 0 H68 C22 180, 96 380, 42 580 C16 680, 44 750, 82 800 H120 Z"
              fill="currentColor"
            />
          </svg>

          {/* Top Bar */}
          <div className="relative z-10">
            <Link href="/" className="inline-flex rounded-md focus-visible:outline-offset-4">
              <BrandLogo inverted />
            </Link>
          </div>

          {/* Center Hero Content + Phone Visual Illustration */}
          <div className="relative z-10 my-auto grid items-center gap-8 xl:grid-cols-[1.08fr_.92fr]">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-pink-300/30 bg-white/10 px-3.5 py-1.5 text-xs font-medium text-purple-100 backdrop-blur-sm">
                <Sparkles className="h-3.5 w-3.5 text-pink-300" aria-hidden="true" />
                AI-Powered Creator Growth Platform
              </div>

              <h2 className="mt-5 font-sans text-3xl font-bold leading-[1.14] tracking-tight xl:text-[2.65rem]">
                Grow, Create &amp; Manage Your Instagram Presence{" "}
                <span className="relative inline-block bg-gradient-to-r from-[#f472b6] via-[#e879f9] to-[#c084fc] bg-clip-text text-transparent">
                  with AI
                  <svg
                    viewBox="0 0 140 12"
                    fill="none"
                    aria-hidden="true"
                    className="absolute -bottom-1.5 left-0 w-full"
                  >
                    <path
                      d="M3 8.5C42 2.5 96 2.5 137 7.5"
                      stroke="#E1306C"
                      strokeWidth="3"
                      strokeLinecap="round"
                    />
                  </svg>
                </span>
              </h2>

              <p className="mt-5 max-w-md text-sm leading-relaxed text-purple-100/85 xl:text-[0.95rem]">
                All-in-one platform for creators to analyze, create, plan and grow smarter on
                Instagram.
              </p>

              <div className="mt-7 grid max-w-lg grid-cols-2 gap-3">
                {HERO_FEATURES.map(({ icon: Icon, title: featTitle, subtitle: featSub }) => (
                  <div
                    key={featTitle}
                    className="flex items-start gap-3 rounded-2xl border border-white/15 bg-white/[0.08] p-3.5 shadow-sm backdrop-blur-md"
                  >
                    <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/15 bg-white/10">
                      <Icon className="h-4 w-4 text-pink-200" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-white">{featTitle}</p>
                      <p className="mt-0.5 truncate text-[11px] text-purple-200/80">{featSub}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Decorative Stylized Phone + Creator Analytics Showcase (no hardcoded fake counts) */}
            <div className="relative hidden items-center justify-center pr-6 xl:flex" aria-hidden="true">
              <div className="absolute h-64 w-64 rounded-full bg-gradient-to-tr from-[#E1306C]/35 via-[#833AB4]/40 to-[#405DE6]/30 blur-2xl" />
              <div className="relative flex w-56 -rotate-6 flex-col justify-between rounded-[2rem] border border-white/25 bg-[#1b0b36]/90 p-4 shadow-[0_30px_70px_rgba(10,3,25,.65)] backdrop-blur-xl">
                {/* Floating AI pill */}
                <div className="absolute -left-10 top-12 flex items-center gap-1.5 rounded-xl border border-white/30 bg-white/95 px-3 py-1.5 text-xs font-bold text-[#6b21a8] shadow-lg">
                  <span>AI</span>
                  <TrendingUp className="h-3.5 w-3.5 text-[#E1306C]" />
                </div>

                {/* Top notch + Creator brand chip */}
                <div className="flex flex-col items-center gap-3 pt-1">
                  <div className="h-1.5 w-14 rounded-full bg-white/20" />
                  <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-tr from-[#833AB4] via-[#E1306C] to-[#F77737] shadow-lg">
                    <Sparkles className="h-8 w-8 text-white" />
                  </div>
                </div>

                {/* Analytics bars */}
                <div className="my-5 rounded-xl border border-white/10 bg-white/[0.06] p-3">
                  <div className="mb-2 flex items-center justify-between text-[10px] text-purple-200/80">
                    <span>Analytics Engine</span>
                    <span className="font-semibold text-pink-300">Live Insights</span>
                  </div>
                  <div className="flex h-16 items-end gap-2">
                    <span className="h-5 flex-1 rounded-t bg-purple-400/60" />
                    <span className="h-8 flex-1 rounded-t bg-purple-400/75" />
                    <span className="h-7 flex-1 rounded-t bg-pink-400/80" />
                    <span className="h-11 flex-1 rounded-t bg-pink-500/90" />
                    <span className="h-14 flex-1 rounded-t bg-gradient-to-t from-[#E1306C] to-[#F77737]" />
                  </div>
                </div>

                {/* Floating Growth & Reel chips */}
                <div className="flex items-center justify-between gap-2">
                  <div className="rounded-xl border border-white/20 bg-white/15 px-3 py-2 text-left backdrop-blur">
                    <p className="text-[10px] text-purple-200/85">Growth Engine</p>
                    <p className="text-xs font-bold text-white">Actionable Plan</p>
                  </div>
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white text-[#6b21a8] shadow-lg">
                    <Play className="h-5 w-5 fill-current" />
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Bottom Creator Motto */}
          <div className="relative z-10 flex items-center gap-3 text-xs text-purple-100/85">
            <div className="rounded-full border border-amber-300/30 bg-white/[0.07] px-4 py-1.5 backdrop-blur-sm">
              <span className="font-semibold text-amber-200">Built for Creators</span>
              <span className="mx-2 text-purple-200/50">•</span>
              <span className="text-purple-100/80">Analyze · Create · Grow · Scale</span>
            </div>
          </div>
        </section>

        {/* Right Elevated White Form Card */}
        <section className="relative flex min-h-screen flex-col items-center justify-center bg-gradient-to-br from-[#f5f2fc] via-[#faf8ff] to-white px-4 py-8 sm:px-6 lg:px-10">
          {/* Compact mobile brand banner strip */}
          <div className="mb-5 flex flex-col items-center gap-2 text-center lg:hidden">
            <Link href="/" className="rounded-md focus-visible:outline-offset-4">
              <BrandLogo />
            </Link>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-purple-200 bg-white px-3 py-0.5 text-[11px] font-medium text-brand-purple shadow-sm">
              <Sparkles className="h-3 w-3 text-brand-pink" aria-hidden="true" />
              AI-Powered Creator Growth Platform
            </span>
          </div>

          <div className="relative w-full max-w-[440px]">
            <div className="rounded-[2rem] border border-purple-100/90 bg-canvas p-6 shadow-[0_24px_70px_rgba(88,28,135,0.12)] sm:p-9">
              <div className="mb-6 text-center">
                <div className="mb-4 hidden justify-center lg:flex">
                  <Link href="/" className="rounded-md focus-visible:outline-offset-4">
                    <BrandLogo />
                  </Link>
                </div>
                <h1 className="font-sans text-2xl font-bold tracking-tight text-ink-primary sm:text-[1.75rem]">
                  {title}
                </h1>
                <p className="mt-1.5 text-sm leading-relaxed text-ink-secondary">{subtitle}</p>
              </div>

              <div className="space-y-4">{children}</div>

              {footer ? (
                <div className="mt-6 border-t border-borderSubtle pt-5 text-center text-sm text-ink-secondary">
                  {footer}
                </div>
              ) : null}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
