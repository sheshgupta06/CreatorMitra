import { Info } from "lucide-react";

import { Badge } from "@/components/ui";
import type { AIProviderName, GenerationMode } from "@/lib/reel-studio-types";

export function GenerationStatus({
  generationMode,
  aiProvider,
  aiModel,
  fallbackReason,
}: {
  generationMode: GenerationMode | null;
  aiProvider: AIProviderName | null;
  aiModel?: string | null;
  fallbackReason?: string | null;
}) {
  if (!generationMode || !aiProvider) {
    return null;
  }

  const tone =
    generationMode === "ai_generated"
      ? "success"
      : generationMode === "user_edited"
        ? "info"
        : "neutral";

  const label =
    generationMode === "ai_generated"
      ? `AI Generated (${aiProvider}${aiModel ? ` • ${aiModel}` : ""})`
      : generationMode === "user_edited"
        ? "Creator Edited Draft"
        : "Deterministic Fallback";

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-borderSubtle bg-surface px-3.5 py-2.5 text-xs">
      <Badge tone={tone}>{label}</Badge>
      {fallbackReason ? (
        <span className="inline-flex items-center gap-1 text-ink-secondary">
          <Info className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />
          {fallbackReason}
        </span>
      ) : (
        <span className="text-ink-muted">
          Production script workspace — review and publish manually to Instagram.
        </span>
      )}
    </div>
  );
}

