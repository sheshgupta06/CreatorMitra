import fs from "fs";
import path from "path";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BLUEPRINT_NAV_ITEMS } from "@/lib/auth-navigation";
import {
  computeTotalSceneSeconds,
  formatScriptExportText,
  reelStudioApi,
  validateReelBrief,
} from "@/lib/reel-studio-api";
import type { ReelContentBrief, ReelScriptPayload } from "@/lib/reel-studio-types";

const BASE_BRIEF: ReelContentBrief = {
  creator_id: "cp-1",
  source_type: "synthetic_demo",
  topic: "Repeatable Weekly Reel Planning",
  content_category: "Creator Education",
  target_audience: "Tech educators",
  content_objective: "Drive saves",
  duration_seconds: 30,
  language: "hinglish",
  tone: "clear, practical",
  content_format: "REEL",
  cta_preference: "Save this checklist",
};

describe("AI Reel Studio client, validation, export & workspace invariants", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("validates brief required fields cleanly before sending API requests", () => {
    expect(validateReelBrief(BASE_BRIEF)).toBeNull();
    expect(validateReelBrief({ ...BASE_BRIEF, topic: "a" })).toContain("topic");
    expect(validateReelBrief({ ...BASE_BRIEF, content_category: "" })).toContain("category");
    expect(validateReelBrief({ ...BASE_BRIEF, target_audience: " " })).toContain("audience");
  });

  it("computes total scene duration and formats clean non-auto-publish script export text", () => {
    const sampleScript: ReelScriptPayload = {
      reel_title: "3-Beat Reel Workflow",
      hook: "Stop staring at blank scripts.",
      introduction: "Use this 3-beat outline.",
      main_content: ["Frame problem", "Show screen fix"],
      scene_sequence: [
        {
          scene_number: 1,
          duration_seconds: 10,
          visual_direction: "Desk close-up",
          voiceover: "Stop staring at blank scripts.",
          on_screen_text: "3-Beat Outline",
          transition_suggestion: "Jump cut",
          editing_notes: "Tight cut",
        },
        {
          scene_number: 2,
          duration_seconds: 20,
          visual_direction: "Screen walkthrough",
          voiceover: "Walk through two concrete examples cleanly.",
          on_screen_text: "Examples",
          transition_suggestion: "Fade",
          editing_notes: "Hold summary",
        },
      ],
      voiceover: {
        language: "hinglish",
        narration_text: "Stop staring at blank scripts. Walk through two concrete examples cleanly.",
        estimated_word_count: 11,
        target_duration_seconds: 30,
        audio_note: "Clean text voiceover script only; CreatorMitra does not synthesize audio files.",
      },
      on_screen_text: ["3-Beat Outline", "Examples"],
      cta: "Save this checklist.",
      estimated_duration: 30,
      total_scene_duration_seconds: 30,
      duration_alignment_note: "Aligned cleanly",
      caption_suggestion: "Save this repeatable framework.",
    };

    expect(computeTotalSceneSeconds(sampleScript.scene_sequence)).toBe(30);
    const exported = formatScriptExportText(sampleScript, 30);
    expect(exported).toContain("TITLE: 3-Beat Reel Workflow");
    expect(exported).toContain("Scenes Total: 30s");
    expect(exported).toContain("review and publish manually to Instagram");
  });

  it("sends X-CSRF-Token on Reel Studio mutations and builds searchable Content Library queries", async () => {
    vi.stubGlobal("document", {
      cookie: "cm_csrf_token=csrf-reel-studio-tok",
    });

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ project_id: "p1", script: {} }), {
          status: 201,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [], pagination: { page: 1 }, stats: {} }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: "p1", status: "archived" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ is_default: false }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    await reelStudioApi.generateScript(BASE_BRIEF, "/api/v1");
    const call0Init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/reel-studio/scripts/generate");
    expect(call0Init.method).toBe("POST");
    expect((call0Init.headers as Record<string, string>)["X-CSRF-Token"]).toBe(
      "csrf-reel-studio-tok"
    );

    await reelStudioApi.listProjects(
      { search: "Batching", content_type: "reel_script", status: "saved", page: 1, page_size: 25 },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      "/api/v1/reel-studio/projects?search=Batching&content_type=reel_script&status=saved&page=1&page_size=25"
    );

    await reelStudioApi.updateProject("p1", { status: "archived" }, "/api/v1");
    const call2Init = fetchMock.mock.calls[2]?.[1] as RequestInit;
    expect(call2Init.method).toBe("PATCH");
    expect((call2Init.headers as Record<string, string>)["X-CSRF-Token"]).toBe(
      "csrf-reel-studio-tok"
    );

    await reelStudioApi.upsertBrandVoice(
      {
        creator_id: "cp-1",
        brand_personality: "Practical educator",
        preferred_tone: "clear",
        language_preference: "english",
        audience_type: "Creators",
        words_to_use: ["workflow"],
        words_to_avoid: ["viral"],
        writing_style: "Short steps",
      },
      "/api/v1"
    );
    expect((fetchMock.mock.calls[3]?.[1] as RequestInit).method).toBe("PUT");

    await reelStudioApi.deleteProject("p1", "/api/v1");
    const call4Init = fetchMock.mock.calls[4]?.[1] as RequestInit;
    expect(fetchMock.mock.calls[4]?.[0]).toBe("/api/v1/reel-studio/projects/p1");
    expect(call4Init.method).toBe("DELETE");
    expect((call4Init.headers as Record<string, string>)["X-CSRF-Token"]).toBe(
      "csrf-reel-studio-tok"
    );
  });

  it("verifies all 12 modular Reel Studio components, /reel-studio route, and active Module 8 nav", () => {
    const module8 = BLUEPRINT_NAV_ITEMS.find((item) => item.id === "ai-reel-studio");
    expect(module8).toBeDefined();
    expect(module8?.href).toBe("/reel-studio");
    expect(module8?.status).toBe("active");

    const componentsDir = path.resolve(__dirname, "../src/components/reel-studio");
    const expectedComponents = [
      "BrandVoiceSettings.tsx",
      "CaptionEditor.tsx",
      "ContentBriefForm.tsx",
      "ContentLibrary.tsx",
      "GenerationStatus.tsx",
      "HashtagPanel.tsx",
      "HookGeneratorPanel.tsx",
      "ReelIdeaPanel.tsx",
      "ReelStudioLayout.tsx",
      "ScenePlanner.tsx",
      "ScriptEditor.tsx",
      "VoiceoverEditor.tsx",
    ];
    for (const file of expectedComponents) {
      expect(fs.existsSync(path.join(componentsDir, file))).toBe(true);
    }

    const layoutSrc = fs.readFileSync(path.join(componentsDir, "ReelStudioLayout.tsx"), "utf-8");
    expect(layoutSrc).toContain("LoadingState");
    expect(layoutSrc).toContain("ErrorState");
    expect(layoutSrc).toContain("EmptyState");
    expect(layoutSrc).toContain("StatusAlert");
  });
});

