"use client";

import { Clapperboard, Clock } from "lucide-react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";
import { computeTotalSceneSeconds } from "@/lib/reel-studio-api";
import type { ReelDurationSeconds, ReelSceneItem } from "@/lib/reel-studio-types";

export function ScenePlanner({
  scenes,
  targetDuration,
  onChangeScenes,
  onRegenerateScenes,
  busy,
}: {
  scenes: ReelSceneItem[];
  targetDuration: ReelDurationSeconds;
  onChangeScenes: (next: ReelSceneItem[]) => void;
  onRegenerateScenes: () => void;
  busy: boolean;
}) {
  const totalSeconds = computeTotalSceneSeconds(scenes);
  const delta = Math.abs(totalSeconds - targetDuration);

  const updateScene = (idx: number, patch: Partial<ReelSceneItem>) => {
    const next = scenes.map((item, i) => (i === idx ? { ...item, ...patch } : item));
    onChangeScenes(next);
  };

  return (
    <Card>
      <CardHeader>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Scene Planner</CardTitle>
            {scenes.length > 0 ? (
              <Badge tone={delta <= 3 ? "success" : "warning"} className="tabular-nums">
                <Clock className="mr-1 h-3 w-3" aria-hidden="true" />
                {totalSeconds}s / {targetDuration}s target
              </Badge>
            ) : null}
          </div>
          <CardDescription>
            Visual direction, voiceover beats, on-screen text, transitions, and edit notes per shot.
          </CardDescription>
        </div>
        <Button variant="outline" size="sm" disabled={busy} onClick={onRegenerateScenes}>
          <Clapperboard className="h-3.5 w-3.5" aria-hidden="true" />
          {busy ? "Updating Scenes..." : "Regenerate Scenes"}
        </Button>
      </CardHeader>

      {scenes.length === 0 ? (
        <EmptyState
          title="No scenes planned yet"
          description="Generate a Full Script or click Regenerate Scenes to break your Reel into timed shots."
        />
      ) : (
        <div className="space-y-3">
          {scenes.map((scene, idx) => (
            <div
              key={scene.scene_number}
              className="rounded-xl border border-borderSubtle bg-surface p-3.5"
            >
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                <span className="font-sans text-xs font-semibold uppercase tracking-wide text-brand-purple">
                  Scene {scene.scene_number}
                </span>
                <label className="flex items-center gap-1.5 text-xs text-ink-secondary">
                  Duration (s)
                  <input
                    type="number"
                    min={2}
                    max={60}
                    value={scene.duration_seconds}
                    onChange={(e) =>
                      updateScene(idx, { duration_seconds: Math.max(2, Number(e.target.value) || 2) })
                    }
                    className="h-8 w-16 rounded-md border border-borderSubtle bg-canvas px-2 text-xs text-ink-primary tabular-nums"
                  />
                </label>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="space-y-1">
                  <label
                    htmlFor={`scene-vis-${scene.scene_number}`}
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    Visual Direction
                  </label>
                  <textarea
                    id={`scene-vis-${scene.scene_number}`}
                    rows={2}
                    value={scene.visual_direction}
                    onChange={(e) => updateScene(idx, { visual_direction: e.target.value })}
                    className="w-full rounded-lg border border-borderSubtle bg-canvas p-2 text-xs text-ink-primary focus:border-brand-blue focus:outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label
                    htmlFor={`scene-vo-${scene.scene_number}`}
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    Scene Voiceover
                  </label>
                  <textarea
                    id={`scene-vo-${scene.scene_number}`}
                    rows={2}
                    value={scene.voiceover}
                    onChange={(e) => updateScene(idx, { voiceover: e.target.value })}
                    className="w-full rounded-lg border border-borderSubtle bg-canvas p-2 text-xs text-ink-primary focus:border-brand-blue focus:outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label
                    htmlFor={`scene-txt-${scene.scene_number}`}
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    On-Screen Text
                  </label>
                  <input
                    id={`scene-txt-${scene.scene_number}`}
                    type="text"
                    value={scene.on_screen_text}
                    onChange={(e) => updateScene(idx, { on_screen_text: e.target.value })}
                    className="h-9 w-full rounded-lg border border-borderSubtle bg-canvas px-2.5 text-xs text-ink-primary focus:border-brand-blue focus:outline-none"
                  />
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div className="space-y-1">
                    <label
                      htmlFor={`scene-trans-${scene.scene_number}`}
                      className="block text-xs font-medium text-ink-secondary"
                    >
                      Transition
                    </label>
                    <input
                      id={`scene-trans-${scene.scene_number}`}
                      type="text"
                      value={scene.transition_suggestion}
                      onChange={(e) =>
                        updateScene(idx, { transition_suggestion: e.target.value })
                      }
                      className="h-9 w-full rounded-lg border border-borderSubtle bg-canvas px-2.5 text-xs text-ink-primary focus:border-brand-blue focus:outline-none"
                    />
                  </div>
                  <div className="space-y-1">
                    <label
                      htmlFor={`scene-notes-${scene.scene_number}`}
                      className="block text-xs font-medium text-ink-secondary"
                    >
                      Editing Notes
                    </label>
                    <input
                      id={`scene-notes-${scene.scene_number}`}
                      type="text"
                      value={scene.editing_notes}
                      onChange={(e) => updateScene(idx, { editing_notes: e.target.value })}
                      className="h-9 w-full rounded-lg border border-borderSubtle bg-canvas px-2.5 text-xs text-ink-primary focus:border-brand-blue focus:outline-none"
                    />
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

