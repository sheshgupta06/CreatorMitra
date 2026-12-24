import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import type { InputHTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/cn";

export interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  error?: string | null;
  leftIcon?: ReactNode;
  rightAddon?: ReactNode;
}

export function TextField({
  id,
  label,
  hint,
  error,
  leftIcon,
  rightAddon,
  className,
  ...props
}: TextFieldProps) {
  const inputId = id ?? props.name ?? label.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errorId = error ? `${inputId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="space-y-1.5">
      <label htmlFor={inputId} className="block text-sm font-medium text-ink-primary">
        {label}
      </label>
      <div className="relative">
        {leftIcon ? (
          <span
            className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-ink-muted"
            aria-hidden="true"
          >
            {leftIcon}
          </span>
        ) : null}
        <input
          id={inputId}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={describedBy}
          className={cn(
            "h-11 w-full rounded-xl border bg-canvas text-sm text-ink-primary placeholder:text-ink-muted transition",
            "focus:border-brand-purple focus:outline-none focus:ring-2 focus:ring-brand-purple/20",
            "disabled:cursor-not-allowed disabled:bg-muted disabled:opacity-60",
            leftIcon ? "pl-10" : "px-3.5",
            rightAddon ? "pr-10" : "pr-3.5",
            error ? "border-rose-400" : "border-borderSubtle",
            className
          )}
          {...props}
        />
        {rightAddon ? (
          <span className="absolute inset-y-0 right-2 flex items-center">{rightAddon}</span>
        ) : null}
      </div>
      {hint ? (
        <p id={hintId} className="text-xs text-ink-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="text-xs font-medium text-rose-700" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export type AlertTone = "info" | "success" | "warning" | "error";

const ALERT_STYLES: Record<AlertTone, string> = {
  info: "border-blue-200 bg-blue-50 text-blue-900",
  success: "border-emerald-200 bg-emerald-50 text-emerald-900",
  warning: "border-amber-200 bg-amber-50 text-amber-900",
  error: "border-rose-200 bg-rose-50 text-rose-900",
};

export function StatusAlert({
  tone = "info",
  title,
  description,
  action,
}: {
  tone?: AlertTone;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  const Icon = tone === "success" ? CheckCircle2 : tone === "info" ? Info : AlertCircle;
  const role = tone === "error" || tone === "warning" ? "alert" : "status";

  return (
    <div role={role} className={cn("rounded-lg border p-3.5 text-sm", ALERT_STYLES[tone])}>
      <div className="flex items-start gap-2.5">
        <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div className="min-w-0 flex-1 space-y-1">
          <p className="font-sans text-sm font-semibold">{title}</p>
          <p className="text-xs leading-relaxed sm:text-sm">{description}</p>
          {action ? <div className="pt-1.5">{action}</div> : null}
        </div>
      </div>
    </div>
  );
}
