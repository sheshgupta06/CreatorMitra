"use client";

import { Check, Copy, MessageSquareText } from "lucide-react";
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
import type { CaptionVariantItem } from "@/lib/reel-studio-types";

export function CaptionEditor({
  captions,
  ctaOptions,
  includeEmojis,
  onToggleEmojis,
  onGenerateCaptions,
  onApplyCaption,
  busy,
}: {
  captions: CaptionVariantItem[];
  ctaOptions: string[];
  includeEmojis: boolean;
  onToggleEmojis: (next: boolean) => void;
  onGenerateCaptions: () => void;
  onApplyCaption: (captionText: string, ctaLine: string) => void;
  busy: boolean;
}) {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const handleCopy = async (idx: number, cap: CaptionVariantItem) => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(`${cap.caption_text}\n\n${cap.cta_line}`);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx(null), 1500);
    }
  };

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Caption &amp; CTA Variants</CardTitle>
          <CardDescription>
            Short, detailed, educational, storytelling, and promotional captions with ethical CTAs.
          </CardDescription>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-ink-primary">
            <input
              type="checkbox"
              checked={includeEmojis}
              onChange={(e) => onToggleEmojis(e.target.checked)}
              className="h-4 w-4 rounded border-borderSubtle text-brand-pink focus:ring-brand-blue"
            />
            Include Emojis
          </label>
          <Button variant="outline" size="sm" disabled={busy} onClick={onGenerateCaptions}>
            <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Generating..." : "Regenerate Captions"}
          </Button>
        </div>
      </CardHeader>

      {captions.length === 0 ? (
        <EmptyState
          title="No captions generated yet"
          description="Click Generate Captions to draft 5 style variations paired with non-spammy CTAs."
        />
      ) : (
        <div className="space-y-3">
          {captions.map((cap, idx) => (
            <div
              key={`${cap.style}-${idx}`}
              className="rounded-xl border border-borderSubtle bg-surface p-3.5"
            >
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <Badge tone="info">{cap.style.toUpperCase()}</Badge>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => onApplyCaption(cap.caption_text, cap.cta_line)}
                  >
                    Use in Script
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void handleCopy(idx, cap)}
                  >
                    {copiedIdx === idx ? (
                      <Check className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {copiedIdx === idx ? "Copied" : "Copy"}
                  </Button>
                </div>
              </div>
              <p className="whitespace-pre-line text-sm text-ink-primary">{cap.caption_text}</p>
              <p className="mt-2 text-xs font-medium text-brand-purple">CTA: {cap.cta_line}</p>
            </div>
          ))}

          {ctaOptions.length > 0 ? (
            <div className="rounded-xl border border-borderSubtle bg-canvas p-3">
              <p className="mb-1.5 text-xs font-semibold text-ink-primary">Suggested CTAs</p>
              <ul className="list-disc space-y-1 pl-4 text-xs text-ink-secondary">
                {ctaOptions.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </Card>
  );
}

