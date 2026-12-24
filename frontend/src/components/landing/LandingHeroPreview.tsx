import {
  ArrowRight,
  BarChart2,
  Calendar,
  Check,
  Compass,
  Cpu,
  Heart,
  Home,
  Instagram,
  Layers,
  MessageCircle,
  Play,
  PlayCircle,
  Plus,
  Search,
  Sparkles,
  TrendingUp,
  User,
  Users,
} from "lucide-react";
import Link from "next/link";

const PREVIEW_SIDEBAR_ITEMS = [
  { label: "Dashboard", icon: Home, active: true },
  { label: "Instagram Connect", icon: Instagram, active: false },
  { label: "Profile Intelligence", icon: User, active: false },
  { label: "Content Analyzer", icon: Layers, active: false },
  { label: "Performance Analytics", icon: BarChart2, active: false },
  { label: "Audience Insights", icon: Users, active: false },
  { label: "AI Growth Strategy", icon: Sparkles, active: false },
  { label: "AI Reel Studio", icon: PlayCircle, active: false },
  { label: "Content Calendar", icon: Calendar, active: false },
  { label: "Creator Discovery", icon: Compass, active: false },
  { label: "MCP Integration", icon: Cpu, active: false },
] as const;

export function LandingHeroPreview() {
  return (
    <section className="relative mx-auto max-w-[1280px] px-4 pb-12 pt-10 sm:px-6 lg:px-8 lg:pb-16 lg:pt-14">
      <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-8">
        {/* Left Hero Copy */}
        <div className="space-y-6 lg:col-span-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#E4DDF9] bg-white/90 px-3.5 py-1.5 text-xs font-semibold text-[#5B21B6] shadow-xs">
            <Sparkles className="h-3.5 w-3.5 text-[#8B5CF6]" aria-hidden="true" />
            AI-Powered Creator Growth Platform
          </div>

          <h1 className="font-sans text-4xl font-extrabold leading-[1.1] tracking-tight text-[#160F2E] sm:text-5xl">
            Your AI Co-Pilot for{" "}
            <span className="bg-gradient-to-r from-[#7C3AED] via-[#C026D3] to-[#EC4899] bg-clip-text text-transparent">
              Instagram Growth
            </span>
          </h1>

          <p className="max-w-xl text-base leading-relaxed text-[#524973] sm:text-[17px]">
            Connect your public Instagram profile, get AI-powered insights, analyze your
            content, and create a clear growth strategy — all in one platform.
          </p>

          <div className="flex flex-wrap items-center gap-3.5">
            <Link
              href="/instagram-connect"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#7C3AED] via-[#A855F7] to-[#EC4899] px-5 py-3 text-sm font-semibold text-white shadow-[0_12px_28px_rgba(124,58,237,0.3)] transition hover:-translate-y-0.5 hover:opacity-95"
            >
              <Instagram className="h-4 w-4" aria-hidden="true" />
              Connect Instagram
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>

            <Link
              href="/#how-it-works"
              className="inline-flex items-center gap-2 rounded-xl border border-[#DFD6FA] bg-white/95 px-5 py-3 text-sm font-semibold text-[#1E1638] shadow-xs transition hover:border-[#C4B5FD] hover:bg-[#FAF8FF]"
            >
              <PlayCircle className="h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
              See How It Works
            </Link>
          </div>

          <ul className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-1 text-xs font-medium text-[#524973]">
            <li className="inline-flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              Public profile data only
            </li>
            <li className="inline-flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              AI-powered insights
            </li>
            <li className="inline-flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              No credit card required
            </li>
          </ul>
        </div>

        {/* Right Hero Product Preview */}
        <div className="relative lg:col-span-7">
          {/* Soft ambient glow */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -inset-4 rounded-[32px] bg-gradient-to-tr from-[#8B5CF6]/20 via-[#EC4899]/15 to-[#6366F1]/20 blur-2xl"
          />

          {/* Floating decorative Instagram tile (top-left) */}
          <div
            aria-hidden="true"
            className="absolute -left-3 top-14 z-20 hidden h-12 w-12 -rotate-12 items-center justify-center rounded-2xl text-white shadow-xl sm:flex"
            style={{
              background:
                "linear-gradient(135deg, #F58529 0%, #DD2A7B 50%, #8134AF 100%)",
            }}
          >
            <Instagram className="h-6 w-6" />
          </div>

          {/* Floating growth arrow (top-right) */}
          <div
            aria-hidden="true"
            className="absolute -right-2 top-8 z-20 hidden h-11 w-11 rotate-12 items-center justify-center rounded-2xl border border-[#E5DDFB] bg-white/95 text-[#7C3AED] shadow-lg sm:flex"
          >
            <TrendingUp className="h-5 w-5" />
          </div>

          {/* Floating Reel tile (bottom-right) */}
          <div
            aria-hidden="true"
            className="absolute -bottom-3 -right-2 z-20 hidden h-12 w-12 rotate-6 items-center justify-center rounded-2xl bg-gradient-to-br from-[#7C3AED] to-[#EC4899] text-white shadow-xl sm:flex"
          >
            <Play className="h-5 w-5 fill-white" />
          </div>

          {/* Browser Window Mockup */}
          <div
            aria-label="Illustrative CreatorMitra workspace preview"
            className="relative overflow-hidden rounded-3xl border border-[#E5DDFB] bg-white shadow-[0_24px_60px_rgba(31,18,68,0.14)]"
          >
            {/* Browser Top Chrome */}
            <div className="flex items-center justify-between border-b border-[#EFEBFB] bg-[#FCFBFF] px-4 py-2.5">
              <div className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
              </div>
              <span className="rounded-full bg-[#F4EEFF] px-2.5 py-0.5 text-[10px] font-semibold text-[#6D28D9]">
                Illustrative Workspace Preview
              </span>
            </div>

            <div className="flex min-h-[360px] bg-[#F7F5FF]">
              {/* Mini Dark Purple Sidebar */}
              <div
                className="hidden w-[168px] shrink-0 flex-col justify-between p-3 text-white sm:flex"
                style={{
                  background:
                    "linear-gradient(180deg, #27124E 0%, #1C0B3A 60%, #130728 100%)",
                }}
              >
                <div className="space-y-2.5">
                  <div className="flex items-center gap-2 px-1.5">
                    <span className="inline-flex h-6 w-6 items-center justify-center rounded-lg bg-gradient-to-br from-[#833AB4] via-[#E1306C] to-[#F77737] text-[10px] font-bold">
                      CM
                    </span>
                    <span className="text-xs font-bold">CreatorMitra</span>
                  </div>
                  <div className="space-y-0.5">
                    {PREVIEW_SIDEBAR_ITEMS.map((item) => {
                      const Icon = item.icon;
                      return (
                        <div
                          key={item.label}
                          className={
                            item.active
                              ? "flex items-center gap-2 rounded-lg bg-gradient-to-r from-[#8B5CF6] to-[#EC4899] px-2 py-1.5 text-[10px] font-semibold text-white"
                              : "flex items-center gap-2 rounded-lg px-2 py-1 text-[10px] text-[#C8BBE8]"
                          }
                        >
                          <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
                          <span className="truncate">{item.label}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Mini Main Workspace */}
              <div className="min-w-0 flex-1 space-y-3 p-3.5 sm:p-4">
                {/* Mini Topbar */}
                <div className="flex items-center justify-between gap-2 rounded-xl border border-[#EAE5FB] bg-white px-3 py-1.5">
                  <div className="flex items-center gap-2 text-[10px] text-[#8E86A8]">
                    <Search className="h-3 w-3" aria-hidden="true" />
                    <span className="truncate">Search creators, content, hashtags...</span>
                  </div>
                  <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#7C3AED] text-[9px] font-bold text-white">
                    CM
                  </span>
                </div>

                {/* Welcome */}
                <div>
                  <p className="font-sans text-sm font-bold text-[#17112E]">
                    Welcome back, <span className="text-[#7C3AED]">Creator!</span> 👋
                  </p>
                  <p className="text-[10px] text-[#645B84]">
                    Here&apos;s your creator overview and Instagram performance at a glance.
                  </p>
                </div>

                {/* Neutral KPI Placeholders */}
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[
                    { label: "Followers", icon: Users },
                    { label: "Reach", icon: PlayCircle },
                    { label: "Likes", icon: Heart },
                    { label: "Comments", icon: MessageCircle },
                  ].map((kpi) => {
                    const Icon = kpi.icon;
                    return (
                      <div
                        key={kpi.label}
                        className="rounded-xl border border-[#EAE5FB] bg-white p-2"
                      >
                        <div className="flex items-center gap-1.5 text-[10px] text-[#645B84]">
                          <Icon className="h-3 w-3 text-[#7C3AED]" aria-hidden="true" />
                          <span>{kpi.label}</span>
                        </div>
                        <p className="mt-1 font-sans text-xs font-bold text-[#17112E]">—</p>
                      </div>
                    );
                  })}
                </div>

                {/* Accounts + Performance Empty Preview */}
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <div className="rounded-xl border border-[#EAE5FB] bg-white p-3">
                    <div className="flex items-center gap-2">
                      <span
                        className="inline-flex h-6 w-6 items-center justify-center rounded-lg text-white"
                        style={{
                          background:
                            "linear-gradient(135deg, #F58529 0%, #DD2A7B 50%, #8134AF 100%)",
                        }}
                      >
                        <Instagram className="h-3.5 w-3.5" aria-hidden="true" />
                      </span>
                      <div>
                        <p className="text-[11px] font-bold text-[#17112E]">
                          Instagram Accounts
                        </p>
                        <p className="text-[9px] text-[#645B84]">
                          Import your public Instagram profile
                        </p>
                      </div>
                    </div>
                    <div className="mt-2.5 inline-flex items-center gap-1 rounded-lg bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-2.5 py-1 text-[10px] font-semibold text-white">
                      <Plus className="h-3 w-3" aria-hidden="true" />
                      Import Public Profile
                    </div>
                  </div>

                  <div className="rounded-xl border border-[#EAE5FB] bg-white p-3">
                    <div className="flex items-center justify-between">
                      <p className="text-[11px] font-bold text-[#17112E]">
                        Profile Performance
                      </p>
                      <span className="text-[9px] text-[#6B6488]">Last 30 Days</span>
                    </div>
                    <div className="mt-2 rounded-lg border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-2.5 text-center">
                      <p className="text-[10px] font-semibold text-[#241B44]">No data yet</p>
                      <p className="text-[9px] text-[#645B84]">
                        Import a profile to see performance insights.
                      </p>
                    </div>
                  </div>
                </div>

                {/* AI Growth Suggestions Bar */}
                <div className="flex items-center justify-between rounded-xl border border-[#E3DAFA] bg-gradient-to-r from-[#FAF7FF] to-white p-2.5">
                  <div className="flex items-center gap-2">
                    <Sparkles className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                    <div>
                      <p className="text-[11px] font-bold text-[#17112E]">
                        AI Growth Suggestions{" "}
                        <span className="ml-1 rounded bg-[#EFEBFB] px-1.5 py-0.5 text-[8px] font-semibold text-[#6D28D9]">
                          AI-GENERATED
                        </span>
                      </p>
                      <p className="text-[9px] text-[#645B84]">
                        Personalized actions derived from your imported profile data.
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
