"use client";

import { Archive, FolderOpen, Search, Trash2 } from "lucide-react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";
import type {
  ProjectContentType,
  ProjectStatus,
  ReelProjectSummary,
} from "@/lib/reel-studio-types";

export function ContentLibrary({
  projects,
  searchQuery,
  typeFilter,
  statusFilter,
  onSearchChange,
  onTypeFilterChange,
  onStatusFilterChange,
  onOpenProject,
  onArchiveProject,
  onDeleteProject,
  busyProjectId,
}: {
  projects: ReelProjectSummary[];
  searchQuery: string;
  typeFilter: ProjectContentType | "ALL";
  statusFilter: ProjectStatus | "ALL";
  onSearchChange: (val: string) => void;
  onTypeFilterChange: (val: ProjectContentType | "ALL") => void;
  onStatusFilterChange: (val: ProjectStatus | "ALL") => void;
  onOpenProject: (projectId: string) => void;
  onArchiveProject: (projectId: string, nextStatus: ProjectStatus) => void;
  onDeleteProject: (projectId: string) => void;
  busyProjectId: string | null;
}) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Private Content Library</CardTitle>
          <CardDescription>
            Search, filter, reopen, edit, archive, or delete your saved scripts, ideas, hooks, and scenes.
          </CardDescription>
        </div>
        <Badge tone="neutral">{projects.length} shown</Badge>
      </CardHeader>

      <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-3">
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-ink-muted"
            aria-hidden="true"
          />
          <label htmlFor="library-search-input" className="sr-only">
            Search saved projects
          </label>
          <input
            id="library-search-input"
            type="search"
            placeholder="Search by title, topic, or category..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas pl-9 pr-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-brand-blue focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="library-type-filter" className="sr-only">
            Filter by content type
          </label>
          <select
            id="library-type-filter"
            value={typeFilter}
            onChange={(e) => onTypeFilterChange(e.target.value as ProjectContentType | "ALL")}
            className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none"
          >
            <option value="ALL">All Content Types</option>
            <option value="reel_script">Reel Scripts</option>
            <option value="reel_idea">Reel Ideas</option>
            <option value="hook_pack">Hooks</option>
            <option value="caption_pack">Captions</option>
            <option value="hashtag_pack">Hashtags</option>
            <option value="scene_plan">Scene Plans</option>
            <option value="repurposed_content">Repurposed Content</option>
          </select>
        </div>

        <div>
          <label htmlFor="library-status-filter" className="sr-only">
            Filter by status
          </label>
          <select
            id="library-status-filter"
            value={statusFilter}
            onChange={(e) => onStatusFilterChange(e.target.value as ProjectStatus | "ALL")}
            className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none"
          >
            <option value="ALL">All Statuses</option>
            <option value="draft">Drafts</option>
            <option value="saved">Saved</option>
            <option value="archived">Archived</option>
          </select>
        </div>
      </div>

      {projects.length === 0 ? (
        <EmptyState
          title="No Content Library items match your current filter"
          description="Generate a Reel script, hook pack, or idea batch to populate your library, or clear your search filters."
        />
      ) : (
        <div className="space-y-3">
          {projects.map((proj) => {
            const isBusy = busyProjectId === proj.id;
            return (
              <div
                key={proj.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-borderSubtle bg-surface p-3.5"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone="info">{proj.content_type.replace(/_/g, " ")}</Badge>
                    <Badge
                      tone={
                        proj.status === "saved"
                          ? "success"
                          : proj.status === "archived"
                            ? "neutral"
                            : "warning"
                      }
                    >
                      {proj.status}
                    </Badge>
                    <Badge tone="neutral">{proj.language}</Badge>
                    <Badge tone="neutral">v{proj.latest_version_number}</Badge>
                  </div>
                  <h3 className="font-sans text-sm font-semibold text-ink-primary">{proj.title}</h3>
                  <p className="text-xs text-ink-secondary">
                    {proj.content_category} • {proj.duration_seconds}s • Mode: {proj.generation_mode}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={isBusy}
                    onClick={() => onOpenProject(proj.id)}
                  >
                    <FolderOpen className="h-3.5 w-3.5" aria-hidden="true" />
                    Open
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={isBusy}
                    onClick={() =>
                      onArchiveProject(proj.id, proj.status === "archived" ? "saved" : "archived")
                    }
                  >
                    <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                    {proj.status === "archived" ? "Restore" : "Archive"}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={isBusy}
                    onClick={() => onDeleteProject(proj.id)}
                    aria-label={`Delete ${proj.title}`}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-700" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}

