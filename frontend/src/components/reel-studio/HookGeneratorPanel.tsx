"use client";

import { Check, Copy, Zap } from "lucide-react";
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
import type { ReelHookItem } from "@/lib/reel-studio-types";

export function HookGeneratorPanel({
  hooks,
  onUseHookInScript,
  onGenerateHooks,
  busy,
}: {
  hooks: ReelHookItem[];
  onUseHookInScript: (hookText: string) => void;
  onGenerateHooks: () => void;
  busy: boolean;
}) {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const handleCopy = async (idx: number, text: string) => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx(null), 1500);
    }
  };

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Opening Hook Generator</CardTitle>
          <CardDescription>
            Curiosity, educational, storytelling, problem-solution, question, and contrarian hooks.
          </CardDescription>
        </div>
        <Button variant="outline" size="sm" disabled={busy} onClick={onGenerateHooks}>
          <Zap className="h-3.5 w-3.5" aria-hidden="true" />
          {busy ? "Generating..." : "Regenerate Hooks"}
        </Button>
      </CardHeader>

      {hooks.length === 0 ? (
        <EmptyState
          title="No opening hooks generated yet"
          description="Click Generate Hooks to produce 6 distinct non-bait opening lines."
        />
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {hooks.map((item, idx) => (
            <div
              key={`${item.style}-${idx}`}
              className="flex flex-col justify-between rounded-xl border border-borderSubtle bg-surface p-3.5"
            >
              <div className="space-y-1.5">
                <Badge tone="info">{item.style.replace(/_/g, " ")}</Badge>
                <p className="text-sm font-medium text-ink-primary">{item.hook_text}</p>
                <p className="text-xs text-ink-muted">{item.delivery_note}</p>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-borderSubtle pt-2.5">
                <Button variant="outline" size="sm" onClick={() => onUseHookInScript(item.hook_text)}>
                  Apply to Script
                </Button>
                <Button variant="ghost" size="sm" onClick={() => void handleCopy(idx, item.hook_text)}>
                  {copiedIdx === idx ? (
                    <Check className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                  ) : (
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  {copiedIdx === idx ? "Copied" : "Copy"}
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

