"use client";

import { Calendar, ChevronDown } from "lucide-react";

import { DATE_RANGE_OPTIONS, type DashboardDateRange } from "@/lib/dashboard-helpers";

interface WelcomeSectionProps {
  userName: string;
  dateRange: DashboardDateRange;
  onDateRangeChange: (range: DashboardDateRange) => void;
}

export function WelcomeSection({
  userName,
  dateRange,
  onDateRangeChange,
}: WelcomeSectionProps) {
  return (
    <section className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
      <div className="min-w-0">
        <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E] sm:text-[26px]">
          Welcome back, <span className="text-[#7C3AED]">{userName}</span>{" "}
          <span aria-hidden="true">👋</span>
        </h1>
        <p className="mt-1 text-sm text-[#5F577C]">
          Here&apos;s your creator overview and Instagram performance at a glance.
        </p>
      </div>

      <div className="relative shrink-0 self-start sm:self-auto">
        <Calendar
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6D28D9]"
          aria-hidden="true"
        />
        <select
          aria-label="Select analytics date range"
          value={dateRange}
          onChange={(event) => onDateRangeChange(event.target.value as DashboardDateRange)}
          className="h-10 appearance-none rounded-xl border border-[#E4DDF9] bg-white pl-9 pr-9 text-sm font-medium text-[#241B44] shadow-xs transition hover:border-[#C8B9F6] focus:border-[#8B5CF6] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/20"
        >
          {DATE_RANGE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#7E7699]"
          aria-hidden="true"
        />
      </div>
    </section>
  );
}
