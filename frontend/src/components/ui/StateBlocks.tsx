import { AlertCircle, Inbox, Loader2 } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "./Button";

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center gap-2.5 rounded-lg border border-borderSubtle bg-surface p-4 text-sm text-ink-secondary"
    >
      <Loader2 className="h-4 w-4 animate-spin text-brand-blue" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-start gap-2 rounded-lg border border-dashed border-borderSubtle bg-surface p-5">
      <div className="flex items-center gap-2 text-ink-primary">
        <Inbox className="h-4 w-4 text-ink-muted" aria-hidden="true" />
        <p className="font-sans text-sm font-semibold">{title}</p>
      </div>
      <p className="text-sm text-ink-secondary">{description}</p>
      {action ? <div className="mt-1">{action}</div> : null}
    </div>
  );
}

export function ErrorState({
  title = "Unable to load data",
  description,
  onRetry,
}: {
  title?: string;
  description: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-4 text-rose-900"
    >
      <div className="flex items-center gap-2">
        <AlertCircle className="h-4 w-4 shrink-0 text-rose-700" aria-hidden="true" />
        <p className="font-sans text-sm font-semibold">{title}</p>
      </div>
      <p className="text-sm text-rose-800">{description}</p>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  );
}
