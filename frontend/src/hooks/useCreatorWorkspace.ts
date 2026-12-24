"use client";

import {
  useInstagramProfile,
  type ProfileOption,
} from "@/components/dashboard/InstagramProfileProvider";

export type { ProfileOption };

export function useCreatorWorkspace() {
  return useInstagramProfile();
}
