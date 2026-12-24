"use client";

import { Check, Copy, Hash } from "lucide-react";
import { useState } from "react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";
import type { HashtagGroupsPayload } from "@/lib/reel-studio-types";

export function HashtagPanel({
  hashtags,
  onGenerateHashtags,
  busy,
}: {
  hashtags: HashtagGroupsPayload | null;
  onGenerateHashtags: () => void;
  busy: boolean;
}) {
  const [copiedAll, setCopiedAll] = useState(false);

  const handleCopyAll = async () => {
    if (!hashtags || typeof navigator === "undefined" || !navigator.clipboard) return;
    const allTags = [
      ...hashtags.broad,
      ...hashtags.niche,
      ...hashtags.topic_specific,
    ].join(" ");
    await navigator.clipboard.writeText(allTags);
    setCopiedAll(true);
    setTimeout(() => setCopiedAll(false), 1500);
  };

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Hashtag Grouping</CardTitle>
          <CardDescription>
            Categorized Broad, Niche, and Topic-Specific tags grounded in your topic without fake viral promises.
          </CardDescription>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {hashtags ? (
            <Button variant="ghost" size="sm" onClick={() => void handleCopyAll()}>
              {copiedAll ? (
                <Check className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
              ) : (
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {copiedAll ? "Copied All" : "Copy All"}
            </Button>
          ) : null}
          <Button variant="outline" size="sm" disabled={busy} onClick={onGenerateHashtags}>
            <Hash className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Generating..." : "Regenerate Hashtags"}
          </Button>
        </div>
      </CardHeader>

      {!hashtags ? (
        <EmptyState
          title="No hashtags generated yet"
          description="Click Generate Hashtags to group relevant Broad, Niche, and Topic-Specific tags."
        />
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {[
              { label: "Broad", items: hashtags.broad, tone: "neutral" as const },
              { label: "Niche", items: hashtags.niche, tone: "info" as const },
              { label: "Topic-Specific", items: hashtags.topic_specific, tone: "success" as const },
            ].map((group) => (
              <div
                key={group.label}
                className="rounded-xl border border-borderSubtle bg-surface p-3.5"
              >
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
                  {group.label}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {group.items.map((tag) => (
                    <Badge key={tag} tone={group.tone}>
                      {tag}
                    </Badge>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <p className="text-xs text-ink-muted">{hashtags.usage_note}</p>
        </div>
      )}
    </Card>
  );
}

