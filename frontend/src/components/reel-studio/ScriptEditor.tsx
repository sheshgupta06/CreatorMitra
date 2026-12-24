"use client";

import { Check, Copy, Download, RefreshCw, Save } from "lucide-react";
import { useState } from "react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  TextField,
} from "@/components/ui";
import { formatScriptExportText } from "@/lib/reel-studio-api";
import type { ReelScriptPayload } from "@/lib/reel-studio-types";

export function ScriptEditor({
  script,
  projectId,
  versionNumber,
  onChangeScript,
  onSaveProject,
  onRegenerateScript,
  saving,
  regenerating,
}: {
  script: ReelScriptPayload | null;
  projectId: string | null;
  versionNumber: number | null;
  onChangeScript: (next: ReelScriptPayload) => void;
  onSaveProject: () => void;
  onRegenerateScript: () => void;
  saving: boolean;
  regenerating: boolean;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopyFullScript = async () => {
    if (!script || typeof navigator === "undefined" || !navigator.clipboard) return;
    await navigator.clipboard.writeText(
      formatScriptExportText(script, script.estimated_duration)
    );
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const handleDownloadTxt = () => {
    if (!script || typeof window === "undefined") return;
    const text = formatScriptExportText(script, script.estimated_duration);
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const slug = script.reel_title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 48);
    link.download = `${slug || "reel-script"}.txt`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <Card>
      <CardHeader>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Reel Script Editor</CardTitle>
            {versionNumber !== null ? (
              <Badge tone="neutral">Version v{versionNumber}</Badge>
            ) : null}
            {script ? (
              <Badge tone="info" className="tabular-nums">
                {script.estimated_duration}s Target
              </Badge>
            ) : null}
          </div>
          <CardDescription>
            {script
              ? script.duration_alignment_note
              : "Edit hook, introduction, talking points, on-screen cues, CTA, and caption before saving or exporting."}
          </CardDescription>
        </div>

        {script ? (
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={regenerating}
              onClick={onRegenerateScript}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              {regenerating ? "Regenerating..." : "Regenerate"}
            </Button>
            <Button variant="outline" size="sm" onClick={() => void handleCopyFullScript()}>
              {copied ? (
                <Check className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
              ) : (
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {copied ? "Copied" : "Copy Script"}
            </Button>
            <Button variant="outline" size="sm" onClick={handleDownloadTxt}>
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Export .txt
            </Button>
            <Button variant="primary" size="sm" disabled={saving} onClick={onSaveProject}>
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              {saving ? "Saving..." : projectId ? "Save Revision" : "Save to Library"}
            </Button>
          </div>
        ) : null}
      </CardHeader>

      {!script ? (
        <EmptyState
          title="No Reel script loaded yet"
          description="Fill out your Reel Content Brief and click Generate Full Script, or open a saved project from your Content Library."
        />
      ) : (
        <div className="space-y-4">
          <TextField
            id="script-editor-title"
            label="Reel Title"
            value={script.reel_title}
            maxLength={220}
            onChange={(e) => onChangeScript({ ...script, reel_title: e.target.value })}
          />

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="script-editor-hook"
                className="block text-sm font-medium text-ink-primary"
              >
                Opening Hook (0-3s)
              </label>
              <textarea
                id="script-editor-hook"
                rows={3}
                value={script.hook}
                onChange={(e) => onChangeScript({ ...script, hook: e.target.value })}
                className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="script-editor-intro"
                className="block text-sm font-medium text-ink-primary"
              >
                Introduction
              </label>
              <textarea
                id="script-editor-intro"
                rows={3}
                value={script.introduction}
                onChange={(e) => onChangeScript({ ...script, introduction: e.target.value })}
                className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="script-editor-main"
              className="block text-sm font-medium text-ink-primary"
            >
              Main Content Points (one beat per line)
            </label>
            <textarea
              id="script-editor-main"
              rows={4}
              value={script.main_content.join("\n")}
              onChange={(e) =>
                onChangeScript({
                  ...script,
                  main_content: e.target.value
                    .split("\n")
                    .map((line) => line.trim())
                    .filter(Boolean),
                })
              }
              className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="script-editor-onscreen"
                className="block text-sm font-medium text-ink-primary"
              >
                On-Screen Text Cues (one per line)
              </label>
              <textarea
                id="script-editor-onscreen"
                rows={3}
                value={script.on_screen_text.join("\n")}
                onChange={(e) =>
                  onChangeScript({
                    ...script,
                    on_screen_text: e.target.value
                      .split("\n")
                      .map((line) => line.trim())
                      .filter(Boolean),
                  })
                }
                className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="script-editor-cta"
                className="block text-sm font-medium text-ink-primary"
              >
                Call to Action (CTA)
              </label>
              <textarea
                id="script-editor-cta"
                rows={3}
                value={script.cta}
                onChange={(e) => onChangeScript({ ...script, cta: e.target.value })}
                className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="script-editor-caption"
              className="block text-sm font-medium text-ink-primary"
            >
              Caption Draft
            </label>
            <textarea
              id="script-editor-caption"
              rows={3}
              value={script.caption_suggestion}
              onChange={(e) =>
                onChangeScript({ ...script, caption_suggestion: e.target.value })
              }
              className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
            />
          </div>
        </div>
      )}
    </Card>
  );
}

