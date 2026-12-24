"use client";

import { ChevronDown, Instagram, Plus } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui";
import type { ProfileOption } from "@/hooks/useCreatorWorkspace";

interface ProfileSelectorBarProps {
  profiles: ProfileOption[];
  selectedProfileId: string | null;
  onSelectProfile: (profileId: string) => void;
  loading?: boolean;
}

export function ProfileSelectorBar({
  profiles,
  selectedProfileId,
  onSelectProfile,
  loading = false,
}: ProfileSelectorBarProps) {
  if (loading) {
    return (
      <div className="h-10 w-56 animate-pulse rounded-xl border border-[#EAE5FB] bg-white" />
    );
  }

  if (profiles.length === 0) {
    return (
      <Link href="/instagram-connect">
        <Button
          variant="primary"
          size="sm"
          className="rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-xs font-semibold"
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          Import Instagram Profile
        </Button>
      </Link>
    );
  }

  return (
    <div className="relative inline-flex items-center">
      <Instagram
        className="pointer-events-none absolute left-3 h-4 w-4 text-[#C81E5A]"
        aria-hidden="true"
      />
      <select
        aria-label="Select Instagram profile"
        value={selectedProfileId ?? ""}
        onChange={(event) => onSelectProfile(event.target.value)}
        className="h-10 max-w-[260px] appearance-none rounded-xl border border-[#E4DDF9] bg-white pl-9 pr-9 text-sm font-semibold text-[#1E1638] shadow-xs transition hover:border-[#C8B9F6] focus:border-[#8B5CF6] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/20"
      >
        {profiles.map((profile) => (
          <option key={profile.id} value={profile.id}>
            @{profile.username}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-3 h-4 w-4 text-[#7E7699]"
        aria-hidden="true"
      />
    </div>
  );
}
