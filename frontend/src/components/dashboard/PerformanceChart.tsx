"use client";

import { BarChart3 } from "lucide-react";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui";
import { cn } from "@/lib/cn";
import type { PerformanceSnapshotItem } from "@/lib/creator-data-types";
import { formatAxisDate, formatCompactMetric } from "@/lib/dashboard-helpers";

export type ChartMetricKey = "reach" | "likes" | "comments";

interface PerformanceChartProps {
  snapshots: PerformanceSnapshotItem[];
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
  hasProfile: boolean;
}

const METRIC_OPTIONS: ReadonlyArray<{ key: ChartMetricKey; label: string }> = [
  { key: "reach", label: "Reach" },
  { key: "likes", label: "Likes" },
  { key: "comments", label: "Comments" },
];

interface ChartPoint {
  date: string;
  label: string;
  value: number;
  x: number;
  y: number;
}

function buildSmoothPath(points: readonly ChartPoint[]): string {
  if (points.length === 0) {
    return "";
  }
  if (points.length === 1) {
    return `M ${points[0].x} ${points[0].y}`;
  }
  let path = `M ${points[0].x} ${points[0].y}`;
  for (let i = 0; i < points.length - 1; i += 1) {
    const p0 = points[i];
    const p1 = points[i + 1];
    const midX = (p0.x + p1.x) / 2;
    path += ` C ${midX} ${p0.y}, ${midX} ${p1.y}, ${p1.x} ${p1.y}`;
  }
  return path;
}

export function PerformanceChart({
  snapshots,
  loading,
  error,
  onRetry,
  hasProfile,
}: PerformanceChartProps) {
  const [selectedMetric, setSelectedMetric] = useState<ChartMetricKey>("reach");
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  const width = 640;
  const height = 220;
  const padLeft = 48;
  const padRight = 18;
  const padTop = 20;
  const padBottom = 32;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const { points, maxVal, yTicks } = useMemo(() => {
    const valid = [...snapshots]
      .filter((item) => item[selectedMetric] !== null && item[selectedMetric] !== undefined)
      .sort((a, b) => a.snapshot_date.localeCompare(b.snapshot_date));

    if (valid.length === 0) {
      return { points: [] as ChartPoint[], maxVal: 0, yTicks: [0] };
    }

    const rawMax = Math.max(...valid.map((item) => item[selectedMetric] ?? 0), 1);
    const niceMax = Math.ceil(rawMax * 1.15);

    const mapped: ChartPoint[] = valid.map((item, idx) => {
      const value = item[selectedMetric] ?? 0;
      const x =
        valid.length === 1
          ? padLeft + plotW / 2
          : padLeft + (idx / (valid.length - 1)) * plotW;
      const y = padTop + plotH - (value / niceMax) * plotH;
      return {
        date: item.snapshot_date,
        label: formatAxisDate(item.snapshot_date),
        value,
        x,
        y,
      };
    });

    const ticks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => Math.round(niceMax * ratio));
    return { points: mapped, maxVal: niceMax, yTicks: ticks };
  }, [snapshots, selectedMetric, plotW, plotH]);

  const activePoint =
    hoveredIndex !== null && points[hoveredIndex]
      ? points[hoveredIndex]
      : points.length > 0
        ? points[points.length - 1]
        : null;

  const linePath = useMemo(() => buildSmoothPath(points), [points]);
  const areaPath = useMemo(() => {
    if (points.length === 0) {
      return "";
    }
    const baseY = padTop + plotH;
    return `${linePath} L ${points[points.length - 1].x} ${baseY} L ${points[0].x} ${baseY} Z`;
  }, [linePath, points, plotH]);

  const activeMetricLabel =
    METRIC_OPTIONS.find((opt) => opt.key === selectedMetric)?.label ?? "Reach";

  return (
    <section
      id="performance-chart"
      className="flex flex-col rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-sans text-base font-bold text-[#17112E]">
            Profile Performance
          </h2>
          <p className="text-xs text-[#645B84]">Key metrics over time</p>
        </div>

        <div
          role="tablist"
          aria-label="Chart metric selector"
          className="inline-flex rounded-xl border border-[#EAE5FB] bg-[#FAF8FF] p-1"
        >
          {METRIC_OPTIONS.map((option) => {
            const active = selectedMetric === option.key;
            return (
              <button
                key={option.key}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  setSelectedMetric(option.key);
                  setHoveredIndex(null);
                }}
                className={cn(
                  "rounded-lg px-3 py-1 text-xs font-semibold transition",
                  active
                    ? "bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-white shadow-xs"
                    : "text-[#5C5478] hover:text-[#17112E]"
                )}
              >
                {option.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="mt-4 flex-1">
        {loading ? (
          <div className="h-[220px] w-full animate-pulse rounded-2xl bg-[#F6F3FF]" />
        ) : error ? (
          <div className="flex h-[220px] flex-col items-center justify-center rounded-2xl border border-rose-200 bg-rose-50/70 p-4 text-center">
            <p className="text-sm font-semibold text-rose-900">
              Unable to load performance history
            </p>
            <p className="mt-1 text-xs text-rose-700">{error}</p>
            {onRetry ? (
              <Button variant="outline" size="sm" className="mt-3" onClick={onRetry}>
                Retry
              </Button>
            ) : null}
          </div>
        ) : points.length === 0 ? (
          <div className="flex h-[220px] flex-col items-center justify-center rounded-2xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-5 text-center">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#EFEBFB] text-[#7C3AED]">
              <BarChart3 className="h-5 w-5" aria-hidden="true" />
            </span>
            <p className="mt-2.5 font-sans text-sm font-semibold text-[#241B44]">
              {hasProfile
                ? `No historical ${activeMetricLabel.toLowerCase()} data yet`
                : "Import or connect a profile to view performance"}
            </p>
            <p className="mt-1 max-w-sm text-xs text-[#645B84]">
              {hasProfile
                ? "CreatorMitra only plots measured backend snapshots and never generates synthetic chart values."
                : "Once historical snapshots are collected for your selected profile, date-wise trends will appear here."}
            </p>
          </div>
        ) : (
          <div className="relative">
            {activePoint ? (
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="text-[#645B84]">
                  {activePoint.label} ({activePoint.date})
                </span>
                <span className="rounded-lg bg-[#6D28D9] px-2.5 py-1 font-semibold text-white shadow-xs tabular-nums">
                  {formatCompactMetric(activePoint.value) ?? activePoint.value} {activeMetricLabel}
                </span>
              </div>
            ) : null}

            <svg
              viewBox={`0 0 ${width} ${height}`}
              className="h-[205px] w-full overflow-visible"
              role="img"
              aria-label={`${activeMetricLabel} performance chart`}
            >
              <defs>
                <linearGradient id="cmPerfFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#8B5CF6" stopOpacity="0.28" />
                  <stop offset="100%" stopColor="#8B5CF6" stopOpacity="0.02" />
                </linearGradient>
              </defs>

              {yTicks.map((tick) => {
                const y =
                  maxVal > 0 ? padTop + plotH - (tick / maxVal) * plotH : padTop + plotH;
                return (
                  <g key={tick}>
                    <line
                      x1={padLeft}
                      y1={y}
                      x2={width - padRight}
                      y2={y}
                      stroke="#EFEBFB"
                      strokeDasharray="3 3"
                    />
                    <text
                      x={padLeft - 8}
                      y={y + 4}
                      textAnchor="end"
                      className="fill-[#7E7699] text-[11px] tabular-nums"
                    >
                      {formatCompactMetric(tick) ?? String(tick)}
                    </text>
                  </g>
                );
              })}

              {points.length > 1 ? (
                <path d={areaPath} fill="url(#cmPerfFill)" />
              ) : null}

              {points.length > 1 ? (
                <path
                  d={linePath}
                  fill="none"
                  stroke="#7C3AED"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                />
              ) : null}

              {activePoint ? (
                <line
                  x1={activePoint.x}
                  y1={padTop}
                  x2={activePoint.x}
                  y2={padTop + plotH}
                  stroke="#C4B5FD"
                  strokeDasharray="4 4"
                />
              ) : null}

              {points.map((point, index) => {
                const isSelected = activePoint?.date === point.date;
                const showXLabel =
                  points.length <= 7 ||
                  index === 0 ||
                  index === points.length - 1 ||
                  index % Math.ceil(points.length / 6) === 0;

                return (
                  <g key={point.date}>
                    {showXLabel ? (
                      <text
                        x={point.x}
                        y={height - 8}
                        textAnchor="middle"
                        className="fill-[#7E7699] text-[11px]"
                      >
                        {point.label}
                      </text>
                    ) : null}
                    <circle
                      cx={point.x}
                      cy={point.y}
                      r={isSelected ? 5.5 : 3.5}
                      fill={isSelected ? "#6D28D9" : "#FFFFFF"}
                      stroke="#7C3AED"
                      strokeWidth={isSelected ? 2.5 : 2}
                    />
                    <circle
                      cx={point.x}
                      cy={point.y}
                      r={14}
                      fill="transparent"
                      className="cursor-pointer"
                      onMouseEnter={() => setHoveredIndex(index)}
                      onFocus={() => setHoveredIndex(index)}
                      tabIndex={0}
                      aria-label={`${point.date}: ${point.value} ${activeMetricLabel}`}
                    />
                  </g>
                );
              })}
            </svg>
          </div>
        )}
      </div>
    </section>
  );
}
