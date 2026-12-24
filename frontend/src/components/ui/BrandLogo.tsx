import { cn } from "@/lib/cn";
import { useId } from "react";

interface BrandLogoProps {
  className?: string;
  inverted?: boolean;
}

/**
 * Original CreatorMitra geometric growth-spark brand mark & wordmark.
 * Intentionally distinct from Instagram's camera glyph (DD-001).
 */
export function BrandLogo({ className, inverted = false }: BrandLogoProps) {
  const gradientId = `cmBrandGrad${useId().replace(/:/g, "")}`;
  return (
    <div className={cn("inline-flex items-center gap-2.5", className)}>
      <svg
        width="32"
        height="32"
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <defs>
          <linearGradient
            id={gradientId}
            x1="2"
            y1="30"
            x2="30"
            y2="2"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stopColor="#833AB4" />
            <stop offset="50%" stopColor="#E1306C" />
            <stop offset="100%" stopColor="#F77737" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="28" height="28" rx="8" fill={`url(#${gradientId})`} />
        <path
          d="M9 20.5L13.5 15.5L17 18.5L23 11.5"
          stroke="#FFFFFF"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M19.5 11.5H23V15"
          stroke="#FFFFFF"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span
        className={cn(
          "font-sans text-lg font-bold tracking-tight",
          inverted ? "text-white" : "text-ink-primary"
        )}
      >
        Creator
        <span className={inverted ? "text-pink-200" : "text-brand-purple"}>Mitra</span>
      </span>
    </div>
  );
}
