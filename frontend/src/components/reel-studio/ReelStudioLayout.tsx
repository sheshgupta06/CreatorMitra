"use client";

import { Repeat2, Sparkles } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  LoadingState,
  StatusAlert,
} from "@/components/ui";
import { useInstagramProfile } from "@/components/dashboard/InstagramProfileProvider";
import { creatorDataApi } from "@/lib/creator-data-api";
import type { CreatorMediaItem, CreatorProfileSummary } from "@/lib/creator-data-types";
import { reelStudioApi, validateReelBrief } from "@/lib/reel-studio-api";
import type {
  AIProviderName,
  BrandVoiceProfilePayload,
  BrandVoiceResponse,
  CaptionVariantItem,
  GenerationMode,
  HashtagGroupsPayload,
  ProjectContentType,
  ProjectStatus,
  ReelContentBrief,
  ReelHookItem,
  ReelIdeaItem,
  ReelProjectSummary,
  ReelSceneItem,
  ReelScriptPayload,
  RepurposeTargetFormat,
  RepurposedContentPayload,
  StudioDashboardStats,
  VoiceoverScriptSection,
} from "@/lib/reel-studio-types";

import { BrandVoiceSettings } from "./BrandVoiceSettings";
import { CaptionEditor } from "./CaptionEditor";
import { ContentBriefForm } from "./ContentBriefForm";
import { ContentLibrary } from "./ContentLibrary";
import { GenerationStatus } from "./GenerationStatus";
import { HashtagPanel } from "./HashtagPanel";
import { HookGeneratorPanel } from "./HookGeneratorPanel";
import { ReelIdeaPanel } from "./ReelIdeaPanel";
import { ScenePlanner } from "./ScenePlanner";
import { ScriptEditor } from "./ScriptEditor";
import { VoiceoverEditor } from "./VoiceoverEditor";

type StudioTab = "create" | "ideas" | "captions" | "repurpose" | "library" | "voice";

const DEFAULT_BRIEF: ReelContentBrief = {
  creator_id: null,
  source_type: null,
  topic: "",
  content_category: "Creator Education",
  target_audience: "Creators & learners",
  content_objective: "Increase saves and practical clarity",
  duration_seconds: 30,
  language: "english",
  tone: "clear, practical, authentic",
  content_format: "REEL",
  cta_preference: "Save this checklist",
};

const REPURPOSE_FORMATS: readonly { value: RepurposeTargetFormat; label: string }[] = [
  { value: "reel_script", label: "Instagram Reel Script" },
  { value: "carousel_outline", label: "Carousel Outline" },
  { value: "short_caption", label: "Short Caption" },
  { value: "long_caption", label: "Long Caption" },
  { value: "educational_post", label: "Educational Post" },
  { value: "storytelling_format", label: "Storytelling Format" },
];

export function ReelStudioLayout() {
  const { selectedProfileId: globalSelectedProfileId } = useInstagramProfile();
  const [activeTab, setActiveTab] = useState<StudioTab>("create");
  const [profiles, setProfiles] = useState<CreatorProfileSummary[]>([]);
  const [ownedMedia, setOwnedMedia] = useState<CreatorMediaItem[]>([]);
  const [brandVoice, setBrandVoice] = useState<BrandVoiceResponse | null>(null);
  const [brief, setBrief] = useState<ReelContentBrief>(DEFAULT_BRIEF);

  const [ideas, setIdeas] = useState<ReelIdeaItem[]>([]);
  const [hooks, setHooks] = useState<ReelHookItem[]>([]);
  const [script, setScript] = useState<ReelScriptPayload | null>(null);
  const [scenes, setScenes] = useState<ReelSceneItem[]>([]);
  const [voiceover, setVoiceover] = useState<VoiceoverScriptSection | null>(null);
  const [captions, setCaptions] = useState<CaptionVariantItem[]>([]);
  const [ctaOptions, setCtaOptions] = useState<string[]>([]);
  const [includeEmojis, setIncludeEmojis] = useState<boolean>(false);
  const [hashtags, setHashtags] = useState<HashtagGroupsPayload | null>(null);

  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [activeVersion, setActiveVersion] = useState<number | null>(null);
  const [generationMode, setGenerationMode] = useState<GenerationMode | null>(null);
  const [aiProvider, setAiProvider] = useState<AIProviderName | null>(null);
  const [aiModel, setAiModel] = useState<string | null>(null);
  const [fallbackReason, setFallbackReason] = useState<string | null>(null);

  const [projects, setProjects] = useState<ReelProjectSummary[]>([]);
  const [stats, setStats] = useState<StudioDashboardStats>({
    total_projects: 0,
    draft_count: 0,
    saved_count: 0,
    archived_count: 0,
    saved_ideas_count: 0,
    total_assets_count: 0,
  });
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [typeFilter, setTypeFilter] = useState<ProjectContentType | "ALL">("ALL");
  const [statusFilter, setStatusFilter] = useState<ProjectStatus | "ALL">("ALL");

  const [repurposeSourceText, setRepurposeSourceText] = useState<string>("");
  const [repurposeMediaId, setRepurposeMediaId] = useState<string>("");
  const [repurposeFormat, setRepurposeFormat] = useState<RepurposeTargetFormat>("reel_script");
  const [repurposedOutput, setRepurposedOutput] = useState<RepurposedContentPayload | null>(null);

  const [loadingInit, setLoadingInit] = useState<boolean>(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [busyProjectId, setBusyProjectId] = useState<string | null>(null);
  const [briefError, setBriefError] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [noticeMsg, setNoticeMsg] = useState<string | null>(null);

  const refreshLibrary = useCallback(
    async (opts?: { search?: string; contentType?: ProjectContentType | "ALL"; status?: ProjectStatus | "ALL" }) => {
      const q = opts?.search ?? searchQuery;
      const t = opts?.contentType ?? typeFilter;
      const s = opts?.status ?? statusFilter;
      const res = await reelStudioApi.listProjects({
        search: q.trim() || undefined,
        content_type: t === "ALL" ? undefined : t,
        status: s === "ALL" ? undefined : s,
        page: 1,
        page_size: 25,
      });
      setProjects(res.items);
      setStats(res.stats);
    },
    [searchQuery, typeFilter, statusFilter]
  );

  const loadProfileExtras = useCallback(async (profile: CreatorProfileSummary) => {
    try {
      const voice = await reelStudioApi.getBrandVoice(profile.id);
      setBrandVoice(voice);
      setBrief((prev) => ({
        ...prev,
        creator_id: profile.id,
        source_type: profile.provenance.source_type,
        content_category: prev.content_category || profile.detected_niche || "Creator Education",
      }));
    } catch {
      setBrandVoice(null);
    }
    try {
      const mediaRes = await creatorDataApi.listCreatorMedia(profile.id, {
        page: 1,
        page_size: 15,
        source_type: profile.provenance.source_type,
      });
      setOwnedMedia(mediaRes.items);
    } catch {
      setOwnedMedia([]);
    }
  }, []);

  const loadWorkspace = useCallback(async () => {
    setLoadingInit(true);
    setErrorMsg(null);
    try {
      const [profRes] = await Promise.all([
        creatorDataApi.listMyCreatorProfiles({
          page: 1,
          page_size: 20,
          include_synthetic: true,
          include_public_research: true,
        }),
        refreshLibrary(),
      ]);
      setProfiles(profRes.items);
      const preferredProfile =
        (globalSelectedProfileId
          ? profRes.items.find((p) => p.id === globalSelectedProfileId)
          : null) ??
        profRes.items[0] ??
        null;
      if (preferredProfile) {
        await loadProfileExtras(preferredProfile);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to initialize AI Reel Studio.");
    } finally {
      setLoadingInit(false);
    }
  }, [loadProfileExtras, refreshLibrary, globalSelectedProfileId]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const handleProfileSwitchInBrief = (nextBrief: ReelContentBrief) => {
    if (nextBrief.creator_id && nextBrief.creator_id !== brief.creator_id) {
      const chosen = profiles.find((p) => p.id === nextBrief.creator_id);
      if (chosen) {
        void loadProfileExtras(chosen);
      }
    }
    setBrief(nextBrief);
  };

  const requireValidBrief = (): boolean => {
    const err = validateReelBrief(brief);
    setBriefError(err);
    return err === null;
  };

  const recordOutcome = (meta: {
    generation_mode: GenerationMode;
    ai_provider: AIProviderName;
    ai_model: string | null;
    fallback_reason: string | null;
  }) => {
    setGenerationMode(meta.generation_mode);
    setAiProvider(meta.ai_provider);
    setAiModel(meta.ai_model);
    setFallbackReason(meta.fallback_reason);
  };

  const handleGenerateIdeas = async () => {
    if (!requireValidBrief()) return;
    setBusyAction("ideas");
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const res = await reelStudioApi.generateIdeas({ ...brief, count: 4, save_to_library: true });
      setIdeas(res.ideas);
      recordOutcome(res);
      setActiveTab("ideas");
      setNoticeMsg(`Generated ${res.ideas.length} Reel ideas and saved to Content Library.`);
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to generate Reel ideas.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateHooks = async () => {
    if (!requireValidBrief()) return;
    setBusyAction("hooks");
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const res = await reelStudioApi.generateHooks({ ...brief, save_to_library: true });
      setHooks(res.hooks);
      recordOutcome(res);
      setActiveTab("ideas");
      setNoticeMsg(`Generated ${res.hooks.length} opening hooks.`);
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to generate hooks.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateScript = async () => {
    if (!requireValidBrief()) return;
    setBusyAction("script");
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const res = await reelStudioApi.generateScript({
        ...brief,
        save_to_library: true,
        project_id: activeProjectId,
      });
      setScript(res.script);
      setScenes(res.script.scene_sequence);
      setVoiceover(res.script.voiceover);
      setActiveProjectId(res.project_id);
      setActiveVersion(res.version_number);
      recordOutcome(res);
      setActiveTab("create");
      setNoticeMsg(
        `Reel script generated (${res.script.estimated_duration}s) and saved as v${res.version_number ?? 1}.`
      );
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to generate Reel script.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRegenerateScenes = async () => {
    if (!requireValidBrief()) return;
    setBusyAction("scenes");
    setErrorMsg(null);
    try {
      const res = await reelStudioApi.generateScenes({
        ...brief,
        hook_override: script?.hook ?? null,
        key_points: script?.main_content ?? [],
        save_to_library: false,
      });
      setScenes(res.scenes);
      setVoiceover(res.voiceover);
      if (script) {
        setScript({
          ...script,
          scene_sequence: res.scenes,
          voiceover: res.voiceover,
          total_scene_duration_seconds: res.total_scene_duration_seconds,
        });
      }
      recordOutcome(res);
      setNoticeMsg("Scene plan and separated voiceover script updated.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to regenerate scene plan.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateCaptions = async () => {
    if (!requireValidBrief()) return;
    setBusyAction("captions");
    setErrorMsg(null);
    try {
      const res = await reelStudioApi.generateCaptions({
        ...brief,
        include_emojis: includeEmojis,
        save_to_library: true,
      });
      setCaptions(res.captions);
      setCtaOptions(res.cta_options);
      recordOutcome(res);
      setActiveTab("captions");
      setNoticeMsg(`Generated ${res.captions.length} caption styles and ethical CTA options.`);
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to generate captions.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateHashtags = async () => {
    if (!requireValidBrief()) return;
    setBusyAction("hashtags");
    setErrorMsg(null);
    try {
      const res = await reelStudioApi.generateHashtags({ ...brief, save_to_library: true });
      setHashtags(res.hashtags);
      recordOutcome(res);
      setActiveTab("captions");
      setNoticeMsg("Generated Broad, Niche, and Topic-Specific hashtags.");
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to generate hashtags.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveEditedScript = async () => {
    if (!script) return;
    setBusyAction("save");
    setErrorMsg(null);
    try {
      const syncedScript: ReelScriptPayload = {
        ...script,
        scene_sequence: scenes,
        voiceover: voiceover ?? script.voiceover,
      };
      if (activeProjectId) {
        const updated = await reelStudioApi.updateProject(activeProjectId, {
          title: syncedScript.reel_title,
          content_category: brief.content_category,
          status: "saved",
          duration_seconds: brief.duration_seconds,
          language: brief.language,
          tone: brief.tone,
          cta_preference: syncedScript.cta,
          content_json: syncedScript as unknown as Record<string, unknown>,
          change_note: "Edited and saved from Reel Studio",
        });
        setActiveVersion(updated.latest_version_number);
        recordOutcome(updated);
      } else {
        const created = await reelStudioApi.createProject({
          creator_id: brief.creator_id,
          source_type: brief.source_type,
          title: syncedScript.reel_title,
          topic: brief.topic || syncedScript.reel_title,
          content_category: brief.content_category,
          content_type: "reel_script",
          status: "saved",
          target_audience: brief.target_audience,
          content_objective: brief.content_objective,
          duration_seconds: brief.duration_seconds,
          language: brief.language,
          tone: brief.tone,
          content_format: brief.content_format,
          cta_preference: syncedScript.cta,
          brief_json: brief as unknown as Record<string, unknown>,
          content_json: syncedScript as unknown as Record<string, unknown>,
        });
        setActiveProjectId(created.id);
        setActiveVersion(created.latest_version_number);
        recordOutcome(created);
      }
      setNoticeMsg("Reel script revision saved to your Content Library.");
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save Reel project.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleOpenProject = async (projectId: string) => {
    setBusyProjectId(projectId);
    setErrorMsg(null);
    try {
      const detail = await reelStudioApi.getProject(projectId);
      setActiveProjectId(detail.id);
      setActiveVersion(detail.latest_version_number);
      setBrief({
        creator_id: detail.creator_profile_id,
        source_type: detail.source_type,
        topic: detail.topic,
        content_category: detail.content_category,
        target_audience: detail.target_audience,
        content_objective: detail.content_objective,
        duration_seconds: detail.duration_seconds as 15 | 30 | 45 | 60,
        language: detail.language,
        tone: detail.tone,
        content_format: detail.content_format,
        cta_preference: detail.cta_preference,
      });
      recordOutcome(detail);
      const raw = detail.current_content_json;
      if (detail.content_type === "reel_script" && "reel_title" in raw) {
        const parsed = raw as unknown as ReelScriptPayload;
        setScript(parsed);
        setScenes(parsed.scene_sequence ?? []);
        setVoiceover(parsed.voiceover ?? null);
        setActiveTab("create");
      } else if (detail.content_type === "reel_idea" && Array.isArray(raw.ideas)) {
        setIdeas(raw.ideas as ReelIdeaItem[]);
        setActiveTab("ideas");
      } else if (detail.content_type === "hook_pack" && Array.isArray(raw.hooks)) {
        setHooks(raw.hooks as ReelHookItem[]);
        setActiveTab("ideas");
      } else if (detail.content_type === "caption_pack" && Array.isArray(raw.captions)) {
        setCaptions(raw.captions as CaptionVariantItem[]);
        setCtaOptions((raw.cta_options as string[]) ?? []);
        setActiveTab("captions");
      } else if (detail.content_type === "hashtag_pack" && "broad" in raw) {
        setHashtags(raw as unknown as HashtagGroupsPayload);
        setActiveTab("captions");
      } else {
        setNoticeMsg(`Loaded ${detail.title} (v${detail.latest_version_number}).`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Unable to load project.");
    } finally {
      setBusyProjectId(null);
    }
  };

  const handleArchiveProject = async (projectId: string, nextStatus: ProjectStatus) => {
    setBusyProjectId(projectId);
    setErrorMsg(null);
    try {
      await reelStudioApi.updateProject(projectId, {
        status: nextStatus,
        change_note: `Updated status to ${nextStatus}`,
      });
      await refreshLibrary();
      setNoticeMsg(`Project marked ${nextStatus}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to update project status.");
    } finally {
      setBusyProjectId(null);
    }
  };

  const handleDeleteProject = async (projectId: string) => {
    setBusyProjectId(projectId);
    setErrorMsg(null);
    try {
      await reelStudioApi.deleteProject(projectId);
      if (activeProjectId === projectId) {
        setActiveProjectId(null);
        setActiveVersion(null);
      }
      await refreshLibrary();
      setNoticeMsg("Project removed from Content Library.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to delete project.");
    } finally {
      setBusyProjectId(null);
    }
  };

  const handleSaveBrandVoice = async (payload: BrandVoiceProfilePayload) => {
    setBusyAction("brand_voice");
    setErrorMsg(null);
    try {
      const saved = await reelStudioApi.upsertBrandVoice(payload);
      setBrandVoice(saved);
      setNoticeMsg("Creator Brand Voice preferences saved.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save Brand Voice.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRepurpose = async () => {
    if (!repurposeMediaId && !repurposeSourceText.trim()) {
      setErrorMsg("Select an owned media item or paste creator-owned text to repurpose.");
      return;
    }
    setBusyAction("repurpose");
    setErrorMsg(null);
    try {
      const res = await reelStudioApi.repurposeContent({
        creator_id: brief.creator_id,
        source_type: brief.source_type,
        source_media_id: repurposeMediaId || null,
        source_text: repurposeMediaId ? null : repurposeSourceText.trim(),
        target_format: repurposeFormat,
        language: brief.language,
        duration_seconds: brief.duration_seconds,
        tone: brief.tone,
        save_to_library: true,
      });
      setRepurposedOutput(res.repurposed);
      recordOutcome(res);
      setNoticeMsg("Repurposed content generated and saved to your Content Library.");
      await refreshLibrary();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to repurpose content.");
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Studio Dashboard Header + Live Stats */}
      <section className="rounded-2xl border border-borderSubtle bg-canvas p-5 shadow-card sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="info">Module 8 — AI Reel Studio</Badge>
              <Badge tone="neutral">English • Hindi • Hinglish</Badge>
            </div>
            <h1 className="font-sans text-xl font-bold tracking-tight text-ink-primary sm:text-2xl">
              AI Reel Studio &amp; Script Workspace
            </h1>
            <p className="max-w-2xl text-sm text-ink-secondary">
              Turn creator analytics and your Brand Voice into duration-calibrated Reel scripts,
              hooks, scene plans, voiceover copy, captions, and reusable content library assets.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/dashboard">
              <Button variant="outline" size="sm">
                Dashboard
              </Button>
            </Link>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setActiveTab("create");
                setActiveProjectId(null);
                setActiveVersion(null);
              }}
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              New Reel Project
            </Button>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 border-t border-borderSubtle pt-4 sm:grid-cols-4">
          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <p className="text-xs text-ink-muted">Total Projects</p>
            <p className="font-sans text-xl font-bold text-ink-primary tabular-nums">
              {stats.total_projects}
            </p>
          </div>
          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <p className="text-xs text-ink-muted">Active Drafts</p>
            <p className="font-sans text-xl font-bold text-ink-primary tabular-nums">
              {stats.draft_count}
            </p>
          </div>
          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <p className="text-xs text-ink-muted">Saved Items</p>
            <p className="font-sans text-xl font-bold text-ink-primary tabular-nums">
              {stats.saved_count}
            </p>
          </div>
          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <p className="text-xs text-ink-muted">Saved Reel Ideas</p>
            <p className="font-sans text-xl font-bold text-ink-primary tabular-nums">
              {stats.saved_ideas_count}
            </p>
          </div>
        </div>
      </section>

      {errorMsg ? (
        <ErrorState
          title="AI Reel Studio Error"
          description={errorMsg}
          onRetry={() => void loadWorkspace()}
        />
      ) : null}

      {noticeMsg ? (
        <StatusAlert tone="info" title="Studio Update" description={noticeMsg} />
      ) : null}

      <GenerationStatus
        generationMode={generationMode}
        aiProvider={aiProvider}
        aiModel={aiModel}
        fallbackReason={fallbackReason}
      />

      {/* Responsive Workspace Navigation Tabs */}
      <div
        role="tablist"
        aria-label="AI Reel Studio sections"
        className="flex flex-wrap gap-2 rounded-xl border border-borderSubtle bg-canvas p-2 shadow-card"
      >
        {(
          [
            { id: "create", label: "Script & Scenes" },
            { id: "ideas", label: "Ideas & Hooks" },
            { id: "captions", label: "Captions & Hashtags" },
            { id: "repurpose", label: "Content Repurposing" },
            { id: "library", label: `Content Library (${stats.total_projects})` },
            { id: "voice", label: "Brand Voice" },
          ] as const
        ).map((tab) => (
          <Button
            key={tab.id}
            role="tab"
            aria-selected={activeTab === tab.id}
            variant={activeTab === tab.id ? "primary" : "ghost"}
            size="sm"
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </Button>
        ))}
      </div>

      {loadingInit ? (
        <LoadingState label="Loading Creator Context, Brand Voice & Content Library..." />
      ) : (
        <div className="space-y-6">
          {activeTab === "create" || activeTab === "ideas" || activeTab === "captions" ? (
            <ContentBriefForm
              profiles={profiles}
              brief={brief}
              onChange={handleProfileSwitchInBrief}
              onGenerateScript={() => void handleGenerateScript()}
              onGenerateIdeas={() => void handleGenerateIdeas()}
              onGenerateHooks={() => void handleGenerateHooks()}
              onGenerateCaptions={() => void handleGenerateCaptions()}
              onGenerateHashtags={() => void handleGenerateHashtags()}
              busyAction={busyAction}
              validationError={briefError}
            />
          ) : null}

          {activeTab === "create" ? (
            <div className="space-y-6">
              <ScriptEditor
                script={script}
                projectId={activeProjectId}
                versionNumber={activeVersion}
                onChangeScript={setScript}
                onSaveProject={() => void handleSaveEditedScript()}
                onRegenerateScript={() => void handleGenerateScript()}
                saving={busyAction === "save"}
                regenerating={busyAction === "script"}
              />
              <ScenePlanner
                scenes={scenes}
                targetDuration={brief.duration_seconds}
                onChangeScenes={(next) => {
                  setScenes(next);
                  if (script) {
                    setScript({ ...script, scene_sequence: next });
                  }
                }}
                onRegenerateScenes={() => void handleRegenerateScenes()}
                busy={busyAction === "scenes"}
              />
              <VoiceoverEditor
                voiceover={voiceover}
                onChangeNarration={(nextText) => {
                  if (!voiceover) return;
                  const updatedVo = {
                    ...voiceover,
                    narration_text: nextText,
                    estimated_word_count: Math.max(
                      1,
                      nextText.trim().split(/\s+/).filter(Boolean).length
                    ),
                  };
                  setVoiceover(updatedVo);
                  if (script) {
                    setScript({ ...script, voiceover: updatedVo });
                  }
                }}
              />
            </div>
          ) : null}

          {activeTab === "ideas" ? (
            <div className="space-y-6">
              <ReelIdeaPanel
                ideas={ideas}
                busy={busyAction === "ideas"}
                onGenerateIdeas={() => void handleGenerateIdeas()}
                onSelectIdea={(idea) => {
                  setBrief({
                    ...brief,
                    topic: idea.topic,
                    content_category: idea.category,
                    target_audience: idea.target_audience,
                    content_objective: idea.content_objective,
                    duration_seconds: idea.estimated_duration,
                  });
                  setNoticeMsg(`Loaded idea '${idea.title}' into your Content Brief.`);
                  setActiveTab("create");
                }}
              />
              <HookGeneratorPanel
                hooks={hooks}
                busy={busyAction === "hooks"}
                onGenerateHooks={() => void handleGenerateHooks()}
                onUseHookInScript={(hookText) => {
                  if (script) {
                    setScript({ ...script, hook: hookText });
                    setActiveTab("create");
                    setNoticeMsg("Applied selected hook into your Reel Script Editor.");
                  } else {
                    setBrief({ ...brief, topic: `${brief.topic}`.trim() || hookText.slice(0, 80) });
                    setActiveTab("create");
                    setNoticeMsg("Switch to Script & Scenes and click Generate Full Script.");
                  }
                }}
              />
            </div>
          ) : null}

          {activeTab === "captions" ? (
            <div className="space-y-6">
              <CaptionEditor
                captions={captions}
                ctaOptions={ctaOptions}
                includeEmojis={includeEmojis}
                onToggleEmojis={setIncludeEmojis}
                busy={busyAction === "captions"}
                onGenerateCaptions={() => void handleGenerateCaptions()}
                onApplyCaption={(captionText, ctaLine) => {
                  if (script) {
                    setScript({
                      ...script,
                      caption_suggestion: captionText,
                      cta: ctaLine,
                    });
                    setActiveTab("create");
                    setNoticeMsg("Caption & CTA applied to your active script draft.");
                  }
                }}
              />
              <HashtagPanel
                hashtags={hashtags}
                busy={busyAction === "hashtags"}
                onGenerateHashtags={() => void handleGenerateHashtags()}
              />
            </div>
          ) : null}

          {activeTab === "repurpose" ? (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Content Repurposing Studio</CardTitle>
                  <CardDescription>
                    Transform one of your existing captions, imported posts, or draft scripts into fresh formats without copying third-party content.
                  </CardDescription>
                </div>
              </CardHeader>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="space-y-1.5">
                  <label
                    htmlFor="repurpose-media-select"
                    className="block text-sm font-medium text-ink-primary"
                  >
                    Creator-Owned Imported Post (Optional)
                  </label>
                  <select
                    id="repurpose-media-select"
                    value={repurposeMediaId}
                    onChange={(e) => setRepurposeMediaId(e.target.value)}
                    className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary"
                  >
                    <option value="">Use custom source text below</option>
                    {ownedMedia.map((m) => (
                      <option key={m.id} value={m.id}>
                        {(m.caption || m.external_media_id || m.media_type).slice(0, 64)}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="repurpose-format-select"
                    className="block text-sm font-medium text-ink-primary"
                  >
                    Target Output Format
                  </label>
                  <select
                    id="repurpose-format-select"
                    value={repurposeFormat}
                    onChange={(e) => setRepurposeFormat(e.target.value as RepurposeTargetFormat)}
                    className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary"
                  >
                    {REPURPOSE_FORMATS.map((f) => (
                      <option key={f.value} value={f.value}>
                        {f.label}
                      </option>
                    ))}
                  </select>
                </div>

                {!repurposeMediaId ? (
                  <div className="space-y-1.5 md:col-span-2">
                    <label
                      htmlFor="repurpose-source-text"
                      className="block text-sm font-medium text-ink-primary"
                    >
                      Your Source Draft, Script, or Caption
                    </label>
                    <textarea
                      id="repurpose-source-text"
                      rows={4}
                      placeholder="Paste your existing creator-owned post or script notes..."
                      value={repurposeSourceText}
                      onChange={(e) => setRepurposeSourceText(e.target.value)}
                      className="w-full rounded-lg border border-borderSubtle bg-surface p-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none"
                    />
                  </div>
                ) : null}
              </div>

              <div className="mt-4 border-t border-borderSubtle pt-4">
                <Button
                  variant="primary"
                  size="md"
                  disabled={busyAction === "repurpose"}
                  onClick={() => void handleRepurpose()}
                >
                  <Repeat2 className="h-4 w-4" aria-hidden="true" />
                  {busyAction === "repurpose" ? "Repurposing..." : "Repurpose Owned Content"}
                </Button>
              </div>

              {repurposedOutput ? (
                <div className="mt-5 space-y-2.5 rounded-xl border border-borderSubtle bg-surface p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="info">{repurposedOutput.target_format.replace(/_/g, " ")}</Badge>
                    <Badge tone="neutral">Provenance: {repurposedOutput.source_provenance}</Badge>
                  </div>
                  <h3 className="font-sans text-base font-semibold text-ink-primary">
                    {repurposedOutput.title}
                  </h3>
                  <p className="text-sm font-medium text-brand-purple">
                    {repurposedOutput.hook_or_headline}
                  </p>
                  <ul className="list-disc space-y-1 pl-5 text-sm text-ink-secondary">
                    {repurposedOutput.body_sections.map((sec, idx) => (
                      <li key={idx}>{sec}</li>
                    ))}
                  </ul>
                  <p className="text-xs text-ink-secondary">
                    <strong className="text-ink-primary">Caption: </strong>
                    {repurposedOutput.caption_draft}
                  </p>
                  <p className="text-xs text-ink-muted">{repurposedOutput.originality_note}</p>
                </div>
              ) : (
                <div className="mt-4">
                  <EmptyState
                    title="Ready to repurpose your content"
                    description="Transform an existing caption or note into a structured Reel script, Carousel outline, or Storytelling post."
                  />
                </div>
              )}
            </Card>
          ) : null}

          {activeTab === "library" ? (
            <ContentLibrary
              projects={projects}
              searchQuery={searchQuery}
              typeFilter={typeFilter}
              statusFilter={statusFilter}
              busyProjectId={busyProjectId}
              onSearchChange={(val) => {
                setSearchQuery(val);
                void refreshLibrary({ search: val });
              }}
              onTypeFilterChange={(val) => {
                setTypeFilter(val);
                void refreshLibrary({ contentType: val });
              }}
              onStatusFilterChange={(val) => {
                setStatusFilter(val);
                void refreshLibrary({ status: val });
              }}
              onOpenProject={(id) => void handleOpenProject(id)}
              onArchiveProject={(id, next) => void handleArchiveProject(id, next)}
              onDeleteProject={(id) => void handleDeleteProject(id)}
            />
          ) : null}

          {activeTab === "voice" ? (
            <BrandVoiceSettings
              brandVoice={brandVoice}
              hasCreatorProfile={profiles.length > 0}
              saving={busyAction === "brand_voice"}
              onSave={(payload) => void handleSaveBrandVoice(payload)}
            />
          ) : null}
        </div>
      )}
    </div>
  );
}

