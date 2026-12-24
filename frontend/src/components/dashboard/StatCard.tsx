"use client";

import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/cn";
import { formatCompactMetric } from "@/lib/dashboard-helpers";

interface StatCardProps {
  label: string;
  value: number | null;
  deltaPct: number | null;
  icon: LucideIcon;
  iconBgClass?: string;
  iconColorClass?: string;
  loading?: boolean;
  unavailableHint?: string;
}

export function StatCard({
  label,
  value,
  deltaPct,
  icon: Icon,
  iconBgClass = "from-[#EDE9FE] to-[#F5F3FF]",
  iconColorClass = "text-[#7C3AED]",
  loading = false,
  unavailableHint = "Data unavailable",
}: StatCardProps) {
  if (loading) {
    return (
      <div className="rounded-2xl border border-[#EAE5FB] bg-white p-4 shadow-[0_6px_20px_rgba(31,18,68,0.04)]">
        <div className="flex items-center gap-3.5">
          <div className="h-12 w-12 shrink-0 animate-pulse rounded-2xl bg-[#EFEBFB]" />
          <div className="min-w-0 flex-1 space-y-2">
            <div className="h-6 w-20 animate-pulse rounded-md bg-[#EFEBFB]" />
            <div className="h-3.5 w-24 animate-pulse rounded-md bg-[#F4F1FC]" />
          </div>
        </div>
      </div>
    );
  }

  const formatted = formatCompactMetric(value);
  const isPositive = deltaPct !== null && deltaPct >= 0;

  return (
    <div className="group rounded-2xl border border-[#EAE5FB] bg-white p-4 shadow-[0_6px_20px_rgba(31,18,68,0.04)] transition duration-200 hover:-translate-y-0.5 hover:border-[#D7CBFA] hover:shadow-[0_12px_28px_rgba(91,33,182,0.08)]">
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3.5">
          <span
            className={cn(
              "inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br transition-transform duration-200 group-hover:scale-105",
              iconBgClass
            )}
          >
            <Icon className={cn("h-5 w-5", iconColorClass)} aria-hidden="true" />
          </span>

          <div className="min-w-0">
            {formatted !== null ? (
              <p className="font-sans text-2xl font-bold tracking-tight text-[#17112E] tabular-nums">
                {formatted}
              </p>
            ) : (
              <p className="font-sans text-sm font-semibold text-[#7A7198]">
                {unavailableHint}
              </p>
            )}
            <p className="truncate text-xs font-medium text-[#645B84]">{label}</p>
          </div>
        </div>

        {deltaPct !== null ? (
          <span
            title="Measured change over comparison period"
            className={cn(
              "inline-flex shrink-0 items-center gap-0.5 rounded-full px-2.5 py-1 text-xs font-semibold tabular-nums",
              isPositive
                ? "bg-emerald-50 text-emerald-700"
                : "bg-rose-50 text-rose-700"
            )}
          >
            {isPositive ? (
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ArrowDownRight className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {isPositive ? `+${deltaPct}%` : `${deltaPct}%`}
          </span>
        ) : null}
      </div>
    </div>
  );
}
