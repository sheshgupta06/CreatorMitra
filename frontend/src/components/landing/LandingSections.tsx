"use client";

import {
  ArrowRight,
  BarChart2,
  Calendar,
  CheckCircle2,
  ChevronDown,
  Compass,
  Cpu,
  Instagram,
  Layers,
  PlayCircle,
  ShieldCheck,
  Sparkles,
  Target,
  TrendingUp,
  User,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { cn } from "@/lib/cn";

const HIGHLIGHT_STRIP = [
  { label: "Profile Analysis", href: "/profile-intelligence", icon: BarChart2 },
  { label: "Content Insights", href: "/content-analyzer", icon: PlayCircle },
  { label: "AI Content Creation", href: "/ai-reel-studio", icon: Sparkles },
  { label: "Content Planning", href: "/content-calendar", icon: Calendar },
  { label: "Creator Discovery", href: "/creator-discovery", icon: Users },
  { label: "Integrations", href: "/mcp-integration", icon: Layers },
] as const;

const WHAT_IS_CARDS = [
  {
    title: "Connect & Analyze",
    description: "Import your public Instagram profile and get key insights.",
    icon: Target,
  },
  {
    title: "Get AI Insights",
    description: "Understand what's working and get personalized growth suggestions.",
    icon: Sparkles,
  },
  {
    title: "Create Better Content",
    description: "Generate reel ideas, scripts, captions and hashtags with AI.",
    icon: PlayCircle,
  },
  {
    title: "Plan & Grow",
    description: "Plan your content, track performance and grow consistently.",
    icon: TrendingUp,
  },
] as const;

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Import Profile",
    description: "Import a public Instagram username into your CreatorMitra workspace.",
  },
  {
    step: "02",
    title: "Analyze Content",
    description: "Understand available profile metadata, captions, hashtags, and content data.",
  },
  {
    step: "03",
    title: "Generate AI Insights",
    description: "Get content improvement ideas and evidence-based growth recommendations.",
  },
  {
    step: "04",
    title: "Create & Plan",
    description: "Generate Reel scripts and organize your upcoming posts in Content Calendar.",
  },
] as const;

const ALL_TEN_MODULES = [
  {
    title: "Instagram Connect",
    description: "Import and sync public Instagram profiles with provenance tracking.",
    href: "/instagram-connect",
    icon: Instagram,
  },
  {
    title: "Profile Intelligence",
    description: "Bio positioning, niche clarity, strengths, and AI profile recommendations.",
    href: "/profile-intelligence",
    icon: User,
  },
  {
    title: "Content Analyzer",
    description: "Evaluate hooks, captions, hashtags, and CTAs on synced or draft content.",
    href: "/content-analyzer",
    icon: Layers,
  },
  {
    title: "Performance Analytics",
    description: "Date-wise reach, likes, comments, and views trends from stored snapshots.",
    href: "/performance-analytics",
    icon: BarChart2,
  },
  {
    title: "Audience Insights",
    description: "Engagement patterns and topic interests with clear public-data boundaries.",
    href: "/audience-insights",
    icon: Users,
  },
  {
    title: "AI Growth Strategy",
    description: "Goal-driven content strategy, cadence targets, and 7-day action plans.",
    href: "/ai-growth-strategy",
    icon: Sparkles,
  },
  {
    title: "AI Reel Studio",
    description: "Generate Reel ideas, hooks, scripts, scenes, captions, and hashtags.",
    href: "/ai-reel-studio",
    icon: PlayCircle,
  },
  {
    title: "Content Calendar",
    description: "Month and week content planning with draft, planned, and scheduled states.",
    href: "/content-calendar",
    icon: Calendar,
  },
  {
    title: "Creator Discovery",
    description: "Search imported public creators and save profiles to your research list.",
    href: "/creator-discovery",
    icon: Compass,
  },
  {
    title: "MCP Integration",
    description: "Connect AI assistants via Streamable HTTP tools with real health checks.",
    href: "/mcp-integration",
    icon: Cpu,
  },
] as const;

const WHY_CREATORMITRA = [
  "AI-powered creator insights grounded in your available data",
  "Public profile analysis with clear provenance tracking",
  "Content intelligence for hooks, captions, and hashtags",
  "Personalized growth planning and 7-day action tasks",
  "AI content generation in English, Hindi, and Hinglish",
  "Centralized creator workspace with strict tenant isolation",
] as const;

const FAQ_ITEMS = [
  {
    q: "What is CreatorMitra?",
    a: "CreatorMitra is an AI-powered creator intelligence and growth workspace for Instagram creators. It brings public profile analysis, content evaluation, AI growth strategy, AI Reel script generation, and content planning into one platform.",
  },
  {
    q: "How does Instagram profile import work?",
    a: "Enter any public Instagram username in Instagram Connect. CreatorMitra fetches available public metadata through its data service and saves it to your workspace for analysis.",
  },
  {
    q: "Does CreatorMitra require Instagram login?",
    a: "No. You sign in to CreatorMitra using your email/password or Google account, and you can import public Instagram profiles by username without connecting Meta OAuth.",
  },
  {
    q: "Is private Instagram data available?",
    a: "No. Public profile imports do not provide private account reach, impressions, audience age/gender demographics, or location breakdowns. CreatorMitra clearly marks unavailable metrics instead of inventing numbers.",
  },
  {
    q: "What does AI Reel Studio do?",
    a: "AI Reel Studio generates niche-tailored Reel ideas, opening hooks, full scripts, scene-by-scene outlines, captions, hashtags, and CTAs, and saves your generations for editing and reuse.",
  },
  {
    q: "Can I manage multiple public profiles?",
    a: "Yes. You can import multiple public Instagram profiles and switch between them across the Dashboard and analysis modules using the profile selector.",
  },
  {
    q: "Is CreatorMitra free to use?",
    a: "Yes, you can sign up and use the current workspace modules free without a credit card. Formal paid subscription tiers are not finalized yet and will be announced transparently.",
  },
] as const;

export function LandingSections() {
  const [openFaqIdx, setOpenFaqIdx] = useState<number | null>(0);

  return (
    <div className="space-y-20 pb-16">
      {/* 5. Feature Highlight Strip */}
      <section
        aria-label="Core capability highlights"
        className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8"
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {HIGHLIGHT_STRIP.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.label}
                href={item.href}
                className="group flex items-center gap-2.5 rounded-2xl border border-[#EAE5FB] bg-white/95 px-3.5 py-3 shadow-[0_6px_18px_rgba(31,18,68,0.04)] transition duration-150 hover:-translate-y-0.5 hover:border-[#C4B5FD] hover:shadow-[0_10px_24px_rgba(124,58,237,0.1)]"
              >
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#F4EEFF] text-[#7C3AED] transition group-hover:scale-105">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="text-xs font-semibold text-[#1E1638]">{item.label}</span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* 6. What is CreatorMitra? */}
      <section
        id="what-is-creatormitra"
        className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8"
      >
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-sans text-3xl font-extrabold tracking-tight text-[#160F2E] sm:text-4xl">
            What is <span className="text-[#7C3AED]">CreatorMitra?</span>
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#524973] sm:text-base">
            A complete AI-powered platform for Instagram creators to analyze, plan, create,
            and grow their content with data-driven insights.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {WHAT_IS_CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.title}
                className="rounded-2xl border border-[#EAE5FB] bg-white p-6 shadow-[0_8px_24px_rgba(31,18,68,0.04)] transition hover:-translate-y-0.5 hover:border-[#D0C2FA]"
              >
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F4EEFF] text-[#7C3AED]">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="mt-4 font-sans text-base font-bold text-[#17112E]">
                  {card.title}
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#5F577C]">
                  {card.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* 7. How It Works */}
      <section
        id="how-it-works"
        className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8"
      >
        <div className="rounded-3xl border border-[#E6DFFB] bg-gradient-to-br from-[#F7F3FF] via-white to-[#FDF4FF] p-6 sm:p-10">
          <div className="mx-auto max-w-2xl text-center">
            <span className="inline-flex rounded-full bg-[#EFEBFB] px-3 py-1 text-xs font-semibold text-[#6D28D9]">
              Simple 4-Step Workflow
            </span>
            <h2 className="mt-3 font-sans text-3xl font-extrabold tracking-tight text-[#160F2E]">
              How CreatorMitra Works
            </h2>
          </div>

          <div className="relative mt-10 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_STEPS.map((item, idx) => (
              <div
                key={item.step}
                className="relative rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#7C3AED] to-[#EC4899] font-sans text-xs font-bold text-white">
                    {item.step}
                  </span>
                  {idx < WORKFLOW_STEPS.length - 1 ? (
                    <ArrowRight
                      className="hidden h-4 w-4 text-[#B7A6EE] lg:block"
                      aria-hidden="true"
                    />
                  ) : null}
                </div>
                <h3 className="mt-4 font-sans text-base font-bold text-[#17112E]">
                  {item.title}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#5F577C]">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 8. All 10 Modules */}
      <section id="all-features" className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-sans text-3xl font-extrabold tracking-tight text-[#160F2E]">
            All 10 CreatorMitra Modules
          </h2>
          <p className="mt-2.5 text-sm text-[#524973] sm:text-base">
            Every workflow you need — from importing public profiles to AI Reel scripting and
            content scheduling.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {ALL_TEN_MODULES.map((mod) => {
            const Icon = mod.icon;
            return (
              <Link
                key={mod.href}
                href={mod.href}
                className="group flex flex-col justify-between rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_18px_rgba(31,18,68,0.04)] transition hover:-translate-y-0.5 hover:border-[#C4B5FD]"
              >
                <div>
                  <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#F4EEFF] text-[#7C3AED]">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h3 className="mt-3.5 font-sans text-sm font-bold text-[#17112E]">
                    {mod.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#5F577C]">
                    {mod.description}
                  </p>
                </div>
                <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#7C3AED] group-hover:translate-x-0.5">
                  Open Module
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* 9. Why CreatorMitra */}
      <section className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 items-center gap-8 rounded-3xl border border-[#EAE5FB] bg-white p-6 shadow-[0_10px_30px_rgba(31,18,68,0.05)] sm:p-10 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EFEBFB] px-3 py-1 text-xs font-semibold text-[#6D28D9]">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Built on Real Data Transparency
            </span>
            <h2 className="mt-3 font-sans text-2xl font-extrabold text-[#160F2E] sm:text-3xl">
              Why Creators Choose CreatorMitra
            </h2>
            <p className="mt-2.5 text-sm leading-relaxed text-[#524973]">
              No inflated promises or fabricated numbers — just structured intelligence,
              explainable AI recommendations, and a unified creator workflow.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:col-span-7">
            {WHY_CREATORMITRA.map((point) => (
              <div
                key={point}
                className="flex items-start gap-2.5 rounded-2xl border border-[#EFEBFB] bg-[#FAF8FF] p-3.5"
              >
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-[#7C3AED]"
                  aria-hidden="true"
                />
                <span className="text-xs font-medium leading-relaxed text-[#241B44]">
                  {point}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 10. Pricing Section (Honest / Coming Soon) */}
      <section id="pricing" className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-3xl rounded-3xl border border-[#E5DDFB] bg-gradient-to-br from-white via-[#FAF7FF] to-[#F3ECFF] p-8 text-center shadow-[0_10px_30px_rgba(31,18,68,0.05)]">
          <span className="inline-flex rounded-full bg-[#EFEBFB] px-3 py-1 text-xs font-semibold text-[#6D28D9]">
            Transparent Pricing
          </span>
          <h2 className="mt-3 font-sans text-3xl font-extrabold text-[#160F2E]">
            Free Early Workspace · Paid Plans Coming Soon
          </h2>
          <p className="mx-auto mt-2.5 max-w-xl text-sm leading-relaxed text-[#524973]">
            CreatorMitra is currently available free to explore while subscription tiers are
            being finalized. Start analyzing public profiles and generating content without a
            credit card.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/signup"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#7C3AED] via-[#A855F7] to-[#EC4899] px-5 py-3 text-sm font-semibold text-white shadow-md transition hover:opacity-95"
            >
              Get Started Free
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>

      {/* 11. FAQ Section */}
      <section id="faq" className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-sans text-3xl font-extrabold tracking-tight text-[#160F2E]">
            Frequently Asked Questions
          </h2>
          <p className="mt-2 text-sm text-[#524973]">
            Clear answers about public Instagram imports, AI tools, and data transparency.
          </p>
        </div>

        <div className="mx-auto mt-8 max-w-3xl space-y-2.5">
          {FAQ_ITEMS.map((item, idx) => {
            const isOpen = openFaqIdx === idx;
            return (
              <div
                key={item.q}
                className="rounded-2xl border border-[#EAE5FB] bg-white shadow-xs"
              >
                <button
                  type="button"
                  aria-expanded={isOpen}
                  onClick={() => setOpenFaqIdx(isOpen ? null : idx)}
                  className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left"
                >
                  <span className="font-sans text-sm font-bold text-[#17112E]">{item.q}</span>
                  <ChevronDown
                    className={cn(
                      "h-4 w-4 shrink-0 text-[#7C3AED] transition-transform",
                      isOpen && "rotate-180"
                    )}
                    aria-hidden="true"
                  />
                </button>
                {isOpen ? (
                  <p className="border-t border-[#F4F0FC] px-5 py-3.5 text-sm leading-relaxed text-[#524973]">
                    {item.a}
                  </p>
                ) : null}
              </div>
            );
          })}
        </div>
      </section>

      {/* 12. Final CTA */}
      <section className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        <div
          className="relative overflow-hidden rounded-3xl px-6 py-12 text-center text-white shadow-[0_20px_50px_rgba(39,18,78,0.28)] sm:px-12"
          style={{
            background:
              "linear-gradient(135deg, #27124E 0%, #5B21B6 55%, #C026D3 100%)",
          }}
        >
          <h2 className="font-sans text-3xl font-extrabold tracking-tight sm:text-4xl">
            Ready to Grow Smarter with AI?
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-sm text-purple-100 sm:text-base">
            Turn your creator insights into better content and a smarter growth strategy.
          </p>
          <div className="mt-7 flex justify-center">
            <Link
              href="/signup"
              className="inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 text-sm font-bold text-[#5B21B6] shadow-lg transition hover:bg-purple-50"
            >
              Get Started Free
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
