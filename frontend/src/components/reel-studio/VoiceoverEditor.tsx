"use client";

import { Check, Copy, Mic } from "lucide-react";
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
import type { VoiceoverScriptSection } from "@/lib/reel-studio-types";

export function VoiceoverEditor({
  voiceover,
  onChangeNarration,
}: {
  voiceover: VoiceoverScriptSection | null;
  onChangeNarration: (nextText: string) => void;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!voiceover || typeof navigator === "undefined" || !navigator.clipboard) return;
    await navigator.clipboard.writeText(voiceover.narration_text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <Card>
      <CardHeader>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Voiceover Narration Script</CardTitle>
            {voiceover ? (
              <>
                <Badge tone="info">{voiceover.language.toUpperCase()}</Badge>
                <Badge tone="neutral" className="tabular-nums">
                  {voiceover.narration_text.trim().split(/\s+/).filter(Boolean).length} words (
                  {voiceover.target_duration_seconds}s)
                </Badge>
              </>
            ) : null}
          </div>
          <CardDescription>
            Clean spoken narration separated from camera directions ready for studio recording.
          </CardDescription>
        </div>
        {voiceover ? (
          <Button variant="ghost" size="sm" onClick={() => void handleCopy()}>
            {copied ? (
              <Check className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {copied ? "Copied Narration" : "Copy Narration"}
          </Button>
        ) : null}
      </CardHeader>

      {!voiceover ? (
        <EmptyState
          title="No voiceover script generated yet"
          description="Generate a script or scene plan to isolate clean voiceover narration text."
        />
      ) : (
        <div className="space-y-2.5">
          <label htmlFor="voiceover-narration-input" className="sr-only">
            Voiceover Narration Text
          </label>
          <textarea
            id="voiceover-narration-input"
            rows={5}
            value={voiceover.narration_text}
            onChange={(e) => onChangeNarration(e.target.value)}
            className="w-full rounded-xl border border-borderSubtle bg-surface p-3 text-sm leading-relaxed text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
          />
          <p className="inline-flex items-center gap-1.5 text-xs text-ink-muted">
            <Mic className="h-3.5 w-3.5" aria-hidden="true" />
            {voiceover.audio_note}
          </p>
        </div>
      )}
    </Card>
  );
}

