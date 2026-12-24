"use client";

import { Sparkles } from "lucide-react";

import { Button, Card, CardDescription, CardHeader, CardTitle, TextField } from "@/components/ui";
import type { CreatorProfileSummary } from "@/lib/creator-data-types";
import type {
  ReelContentBrief,
  ReelDurationSeconds,
  ReelLanguage,
} from "@/lib/reel-studio-types";

const DURATION_OPTIONS: readonly ReelDurationSeconds[] = [15, 30, 45, 60];
const LANGUAGE_OPTIONS: readonly { value: ReelLanguage; label: string }[] = [
  { value: "english", label: "English" },
  { value: "hindi", label: "Hindi" },
  { value: "hinglish", label: "Hinglish" },
];

export function ContentBriefForm({
  profiles,
  brief,
  onChange,
  onGenerateScript,
  onGenerateIdeas,
  onGenerateHooks,
  onGenerateCaptions,
  onGenerateHashtags,
  busyAction,
  validationError,
}: {
  profiles: CreatorProfileSummary[];
  brief: ReelContentBrief;
  onChange: (next: ReelContentBrief) => void;
  onGenerateScript: () => void;
  onGenerateIdeas: () => void;
  onGenerateHooks: () => void;
  onGenerateCaptions: () => void;
  onGenerateHashtags: () => void;
  busyAction: string | null;
  validationError: string | null;
}) {
  const isBusy = busyAction !== null;

  const handleProfileChange = (profileId: string) => {
    const found = profiles.find((p) => p.id === profileId) ?? null;
    onChange({
      ...brief,
      creator_id: profileId || null,
      source_type: found?.provenance.source_type ?? null,
    });
  };

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Reel Content Brief</CardTitle>
          <CardDescription>
            Configure your topic, audience, duration, tone, and language before generating assets.
          </CardDescription>
        </div>
      </CardHeader>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {profiles.length > 0 ? (
          <div className="space-y-1.5">
            <label
              htmlFor="reel-brief-profile"
              className="block text-sm font-medium text-ink-primary"
            >
              Creator Profile Context
            </label>
            <select
              id="reel-brief-profile"
              value={brief.creator_id ?? ""}
              onChange={(e) => handleProfileChange(e.target.value)}
              className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
            >
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  @{p.username} ({p.provenance.source_type})
                </option>
              ))}
            </select>
          </div>
        ) : null}

        <TextField
          id="reel-brief-topic"
          label="Reel Topic"
          placeholder="e.g. 3 repeatable workflow habits for solo creators"
          value={brief.topic}
          maxLength={200}
          error={validationError}
          onChange={(e) => onChange({ ...brief, topic: e.target.value })}
        />

        <TextField
          id="reel-brief-category"
          label="Content Category"
          placeholder="e.g. Creator Education"
          value={brief.content_category}
          maxLength={120}
          onChange={(e) => onChange({ ...brief, content_category: e.target.value })}
        />

        <TextField
          id="reel-brief-audience"
          label="Target Audience"
          placeholder="e.g. Beginner tech educators"
          value={brief.target_audience}
          maxLength={200}
          onChange={(e) => onChange({ ...brief, target_audience: e.target.value })}
        />

        <TextField
          id="reel-brief-objective"
          label="Content Objective"
          placeholder="e.g. Increase saves and practical clarity"
          value={brief.content_objective}
          maxLength={200}
          onChange={(e) => onChange({ ...brief, content_objective: e.target.value })}
        />

        <div className="space-y-1.5">
          <label
            htmlFor="reel-brief-duration"
            className="block text-sm font-medium text-ink-primary"
          >
            Reel Duration
          </label>
          <select
            id="reel-brief-duration"
            value={brief.duration_seconds}
            onChange={(e) =>
              onChange({
                ...brief,
                duration_seconds: Number(e.target.value) as ReelDurationSeconds,
              })
            }
            className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
          >
            {DURATION_OPTIONS.map((sec) => (
              <option key={sec} value={sec}>
                {sec} seconds
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="reel-brief-language"
            className="block text-sm font-medium text-ink-primary"
          >
            Language
          </label>
          <select
            id="reel-brief-language"
            value={brief.language}
            onChange={(e) =>
              onChange({
                ...brief,
                language: e.target.value as ReelLanguage,
              })
            }
            className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
          >
            {LANGUAGE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <TextField
          id="reel-brief-tone"
          label="Tone"
          placeholder="e.g. clear, practical, authentic"
          value={brief.tone}
          maxLength={64}
          onChange={(e) => onChange({ ...brief, tone: e.target.value })}
        />

        <TextField
          id="reel-brief-format"
          label="Content Format"
          placeholder="e.g. Talking Head + Screen Demo"
          value={brief.content_format}
          maxLength={64}
          onChange={(e) => onChange({ ...brief, content_format: e.target.value })}
        />

        <TextField
          id="reel-brief-cta"
          label="CTA Preference"
          placeholder="e.g. Save this checklist"
          value={brief.cta_preference}
          maxLength={200}
          onChange={(e) => onChange({ ...brief, cta_preference: e.target.value })}
        />
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-borderSubtle pt-4">
        <Button
          variant="primary"
          size="md"
          disabled={isBusy}
          onClick={onGenerateScript}
        >
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          {busyAction === "script" ? "Generating Script..." : "Generate Full Script"}
        </Button>
        <Button variant="outline" size="sm" disabled={isBusy} onClick={onGenerateIdeas}>
          {busyAction === "ideas" ? "Generating Ideas..." : "Generate Ideas"}
        </Button>
        <Button variant="outline" size="sm" disabled={isBusy} onClick={onGenerateHooks}>
          {busyAction === "hooks" ? "Generating Hooks..." : "Generate Hooks"}
        </Button>
        <Button variant="outline" size="sm" disabled={isBusy} onClick={onGenerateCaptions}>
          {busyAction === "captions" ? "Generating Captions..." : "Generate Captions"}
        </Button>
        <Button variant="outline" size="sm" disabled={isBusy} onClick={onGenerateHashtags}>
          {busyAction === "hashtags" ? "Generating Hashtags..." : "Generate Hashtags"}
        </Button>
      </div>
    </Card>
  );
}

