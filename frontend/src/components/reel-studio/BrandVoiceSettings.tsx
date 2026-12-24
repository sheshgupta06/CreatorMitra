"use client";

import { Save } from "lucide-react";
import { useEffect, useState } from "react";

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
import type {
  BrandVoiceProfilePayload,
  BrandVoiceResponse,
  ReelLanguage,
} from "@/lib/reel-studio-types";

export function BrandVoiceSettings({
  brandVoice,
  hasCreatorProfile,
  onSave,
  saving,
}: {
  brandVoice: BrandVoiceResponse | null;
  hasCreatorProfile: boolean;
  onSave: (payload: BrandVoiceProfilePayload) => void;
  saving: boolean;
}) {
  const [personality, setPersonality] = useState("");
  const [tone, setTone] = useState("");
  const [language, setLanguage] = useState<ReelLanguage>("english");
  const [audience, setAudience] = useState("");
  const [wordsUse, setWordsUse] = useState("");
  const [wordsAvoid, setWordsAvoid] = useState("");
  const [writingStyle, setWritingStyle] = useState("");

  useEffect(() => {
    if (brandVoice) {
      setPersonality(brandVoice.brand_personality);
      setTone(brandVoice.preferred_tone);
      setLanguage(brandVoice.language_preference);
      setAudience(brandVoice.audience_type);
      setWordsUse(brandVoice.words_to_use.join(", "));
      setWordsAvoid(brandVoice.words_to_avoid.join(", "));
      setWritingStyle(brandVoice.writing_style);
    }
  }, [brandVoice]);

  const handleSubmit = () => {
    if (!brandVoice) return;
    onSave({
      creator_id: brandVoice.creator_profile_id,
      brand_personality: personality,
      preferred_tone: tone,
      language_preference: language,
      audience_type: audience,
      words_to_use: wordsUse
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      words_to_avoid: wordsAvoid
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      writing_style: writingStyle,
    });
  };

  return (
    <Card>
      <CardHeader>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Brand Voice Settings</CardTitle>
            {brandVoice ? (
              <Badge tone={brandVoice.is_default ? "neutral" : "success"}>
                {brandVoice.is_default ? "Profile Defaults" : "Saved Custom Voice"}
              </Badge>
            ) : null}
          </div>
          <CardDescription>
            Define personality, preferred tone, default language, vocabulary rules, and writing style per creator.
          </CardDescription>
        </div>
        {hasCreatorProfile && brandVoice ? (
          <Button variant="primary" size="sm" disabled={saving} onClick={handleSubmit}>
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            {saving ? "Saving Voice..." : "Save Brand Voice"}
          </Button>
        ) : null}
      </CardHeader>

      {!hasCreatorProfile || !brandVoice ? (
        <EmptyState
          title="Creator profile needed to save persistent Brand Voice"
          description="You can still customize Language and Tone directly in the Reel Content Brief; connect or upload a creator profile to store persistent Brand Voice rules."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <TextField
            id="brand-voice-personality"
            label="Brand Personality"
            value={personality}
            maxLength={200}
            onChange={(e) => setPersonality(e.target.value)}
          />
          <TextField
            id="brand-voice-tone"
            label="Preferred Tone"
            value={tone}
            maxLength={80}
            onChange={(e) => setTone(e.target.value)}
          />
          <div className="space-y-1.5">
            <label
              htmlFor="brand-voice-lang"
              className="block text-sm font-medium text-ink-primary"
            >
              Default Language Preference
            </label>
            <select
              id="brand-voice-lang"
              value={language}
              onChange={(e) => setLanguage(e.target.value as ReelLanguage)}
              className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
            >
              <option value="english">English</option>
              <option value="hindi">Hindi</option>
              <option value="hinglish">Hinglish</option>
            </select>
          </div>
          <TextField
            id="brand-voice-audience"
            label="Primary Audience Type"
            value={audience}
            maxLength={200}
            onChange={(e) => setAudience(e.target.value)}
          />
          <TextField
            id="brand-voice-use"
            label="Words / Phrases to Use (comma-separated)"
            placeholder="e.g. repeatable, workflow, checklist"
            value={wordsUse}
            onChange={(e) => setWordsUse(e.target.value)}
          />
          <TextField
            id="brand-voice-avoid"
            label="Words / Phrases to Avoid (comma-separated)"
            placeholder="e.g. guaranteed viral, overnight hack"
            value={wordsAvoid}
            onChange={(e) => setWordsAvoid(e.target.value)}
          />
          <div className="space-y-1.5 md:col-span-2">
            <label
              htmlFor="brand-voice-style"
              className="block text-sm font-medium text-ink-primary"
            >
              Writing Style Notes
            </label>
            <textarea
              id="brand-voice-style"
              rows={3}
              value={writingStyle}
              onChange={(e) => setWritingStyle(e.target.value)}
              className="w-full rounded-lg border border-borderSubtle bg-surface p-2.5 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
            />
          </div>
        </div>
      )}
    </Card>
  );
}

