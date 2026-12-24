"use client";

import { ArrowRight, Lightbulb } from "lucide-react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";
import type { ReelIdeaItem } from "@/lib/reel-studio-types";

export function ReelIdeaPanel({
  ideas,
  onSelectIdea,
  onGenerateIdeas,
  busy,
}: {
  ideas: ReelIdeaItem[];
  onSelectIdea: (idea: ReelIdeaItem) => void;
  onGenerateIdeas: () => void;
  busy: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Reel Idea Generator</CardTitle>
          <CardDescription>
            Niche-specific Reel angles tailored to your creator context and target objective.
          </CardDescription>
        </div>
        <Button variant="outline" size="sm" disabled={busy} onClick={onGenerateIdeas}>
          <Lightbulb className="h-3.5 w-3.5" aria-hidden="true" />
          {busy ? "Generating..." : "Refresh Ideas"}
        </Button>
      </CardHeader>

      {ideas.length === 0 ? (
        <EmptyState
          title="No Reel ideas generated yet"
          description="Enter your topic in the Content Brief above and click Generate Ideas to explore tailored concepts."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {ideas.map((idea, idx) => (
            <article
              key={`${idea.title}-${idx}`}
              className="flex flex-col justify-between rounded-xl border border-borderSubtle bg-surface p-4"
            >
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone="info">{idea.suggested_format}</Badge>
                  <Badge tone="neutral">{idea.estimated_duration}s</Badge>
                  <Badge tone="neutral">{idea.category}</Badge>
                </div>
                <h3 className="font-sans text-sm font-semibold text-ink-primary">{idea.title}</h3>
                <p className="text-xs text-ink-secondary">{idea.creative_angle}</p>
                <p className="text-xs text-ink-muted">
                  <strong className="text-ink-secondary">Evidence: </strong>
                  {idea.supporting_evidence}
                </p>
              </div>

              <div className="mt-3 flex items-center justify-between border-t border-borderSubtle pt-2.5">
                <span className="text-xs text-ink-muted">{idea.target_audience}</span>
                <Button variant="ghost" size="sm" onClick={() => onSelectIdea(idea)}>
                  Load Brief
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            </article>
          ))}
        </div>
      )}
    </Card>
  );
}

