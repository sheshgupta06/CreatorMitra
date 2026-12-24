"use client";

import { BarChart3, Calendar, PlayCircle, Rocket, Zap } from "lucide-react";
import Link from "next/link";

const QUICK_ACTION_CARDS = [
  {
    id: "ai-reel-studio",
    label: "AI Reel Studio",
    href: "/ai-reel-studio",
    icon: PlayCircle,
    iconBg: "bg-[#EFEBFB]",
    iconColor: "text-[#7C3AED]",
  },
  {
    id: "content-calendar",
    label: "Content Calendar",
    href: "/content-calendar",
    icon: Calendar,
    iconBg: "bg-sky-50",
    iconColor: "text-sky-600",
  },
  {
    id: "analyze-content",
    label: "Analyze Content",
    href: "/content-analyzer",
    icon: BarChart3,
    iconBg: "bg-fuchsia-50",
    iconColor: "text-fuchsia-600",
  },
  {
    id: "growth-strategy",
    label: "Growth Strategy",
    href: "/ai-growth-strategy",
    icon: Rocket,
    iconBg: "bg-emerald-50",
    iconColor: "text-emerald-600",
  },
] as const;

export function QuickActions() {
  return (
    <section
      id="quick-actions"
      className="flex flex-col rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]"
    >
      <div className="flex items-start gap-2.5">
        <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#F3EFFE] text-[#7C3AED]">
          <Zap className="h-4 w-4" aria-hidden="true" />
        </span>
        <div>
          <h2 className="font-sans text-base font-bold text-[#17112E]">Quick Actions</h2>
          <p className="text-xs text-[#645B84]">Create, plan and analyze faster</p>
        </div>
      </div>

      <div className="mt-4 grid flex-1 grid-cols-2 gap-3">
        {QUICK_ACTION_CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.id}
              href={card.href}
              className="group flex flex-col items-center justify-center gap-2.5 rounded-2xl border border-[#EFEBFB] bg-[#FCFBFF] p-4 text-center transition duration-150 hover:-translate-y-0.5 hover:border-[#CBB8FA] hover:bg-[#F7F3FF] hover:shadow-sm"
            >
              <span
                className={`inline-flex h-11 w-11 items-center justify-center rounded-2xl transition-transform duration-150 group-hover:scale-105 ${card.iconBg}`}
              >
                <Icon className={`h-5 w-5 ${card.iconColor}`} aria-hidden="true" />
              </span>
              <span className="font-sans text-xs font-semibold text-[#1E1638] sm:text-[13px]">
                {card.label}
              </span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
