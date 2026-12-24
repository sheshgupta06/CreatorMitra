"use client";

import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { creatorDataApi } from "@/lib/creator-data-api";
import type { CreatorProfileSummary } from "@/lib/creator-data-types";
import { hikerapiApi } from "@/lib/hikerapi-api";
import { getPublicProfileErrorMessage } from "@/lib/hikerapi-connection-ui";
import type { HikerAPIConnection } from "@/lib/hikerapi-types";

export interface ProfileOption {
  id: string;
  username: string;
  displayName: string;
  followersCount: number | null;
  followingCount: number | null;
  mediaCount: number | null;
  profilePictureUrl: string | null;
  lastSyncedAt: string | null;
  connectionStatus: "connected" | "disconnected" | "dataset";
  sourceType: string;
}

interface InstagramProfileContextValue {
  connections: HikerAPIConnection[];
  creatorProfiles: CreatorProfileSummary[];
  profileOptions: ProfileOption[];
  selectedProfileId: string | null;
  setSelectedProfileId: (profileId: string) => void;
  selectedProfile: ProfileOption | null;
  selectedConnection: HikerAPIConnection | null;
  selectedCreatorProfile: CreatorProfileSummary | null;
  loading: boolean;
  error: string | null;
  reloadProfiles: () => Promise<void>;
}

const InstagramProfileContext = createContext<InstagramProfileContextValue | null>(
  null
);

export function InstagramProfileProvider({ children }: { children: ReactNode }) {
  const { user, status } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  const [connections, setConnections] = useState<HikerAPIConnection[]>([]);
  const [creatorProfiles, setCreatorProfiles] = useState<CreatorProfileSummary[]>([]);
  const [selectedProfileId, setSelectedProfileIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const userId = user?.user_id ?? null;

  const reloadProfiles = useCallback(async () => {
    if (!userId) {
      setConnections([]);
      setCreatorProfiles([]);
      setSelectedProfileIdState(null);
      setError(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    const [connRes, creatorRes] = await Promise.allSettled([
      hikerapiApi.listConnections(),
      creatorDataApi.listMyCreatorProfiles({
        page: 1,
        page_size: 30,
        include_public_research: true,
      }),
    ]);

    if (connRes.status === "fulfilled") {
      setConnections(connRes.value.items);
    } else {
      setConnections([]);
      setError(getPublicProfileErrorMessage(connRes.reason));
    }

    if (creatorRes.status === "fulfilled") {
      setCreatorProfiles(creatorRes.value.items);
    } else {
      setCreatorProfiles([]);
    }

    setLoading(false);
  }, [userId]);

  useEffect(() => {
    if (status === "authenticated" && userId) {
      void reloadProfiles();
    } else if (status === "unauthenticated") {
      setConnections([]);
      setCreatorProfiles([]);
      setSelectedProfileIdState(null);
      setError(null);
      setLoading(false);
    }
  }, [status, userId, reloadProfiles]);

  const profileOptions = useMemo<ProfileOption[]>(() => {
    const byId = new Map<string, ProfileOption>();

    for (const conn of connections) {
      byId.set(conn.profile_id, {
        id: conn.profile_id,
        username: conn.username,
        displayName: conn.full_name || `@${conn.username}`,
        followersCount: conn.follower_count,
        followingCount: conn.following_count,
        mediaCount: conn.media_count,
        profilePictureUrl: conn.profile_picture_url,
        lastSyncedAt: conn.last_synced_at,
        connectionStatus: conn.connection_status,
        sourceType: conn.provenance.source_type,
      });
    }

    for (const prof of creatorProfiles) {
      if (!byId.has(prof.id)) {
        byId.set(prof.id, {
          id: prof.id,
          username: prof.username,
          displayName: prof.display_name || `@${prof.username}`,
          followersCount: prof.followers_count,
          followingCount: prof.following_count,
          mediaCount: prof.media_count,
          profilePictureUrl: prof.profile_picture_url,
          lastSyncedAt: prof.updated_at,
          connectionStatus: "dataset",
          sourceType: prof.provenance.source_type,
        });
      }
    }

    return [...byId.values()];
  }, [connections, creatorProfiles]);

  useEffect(() => {
    if (profileOptions.length === 0) {
      setSelectedProfileIdState(null);
      return;
    }

    const urlProfileId =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("profileId")
        : null;

    if (urlProfileId && profileOptions.some((p) => p.id === urlProfileId)) {
      setSelectedProfileIdState(urlProfileId);
      return;
    }

    if (
      selectedProfileId &&
      profileOptions.some((p) => p.id === selectedProfileId)
    ) {
      return;
    }

    const preferred =
      profileOptions.find((p) => p.connectionStatus === "connected") ??
      profileOptions[0];
    setSelectedProfileIdState(preferred.id);
  }, [profileOptions, selectedProfileId]);

  const setSelectedProfileId = useCallback(
    (profileId: string) => {
      setSelectedProfileIdState(profileId);
      if (typeof window !== "undefined") {
        const params = new URLSearchParams(window.location.search);
        params.set("profileId", profileId);
        router.replace(`${pathname}?${params.toString()}`, { scroll: false });
      }
    },
    [pathname, router]
  );

  const selectedProfile = useMemo(
    () => profileOptions.find((p) => p.id === selectedProfileId) ?? null,
    [profileOptions, selectedProfileId]
  );

  const selectedConnection = useMemo(
    () => connections.find((c) => c.profile_id === selectedProfileId) ?? null,
    [connections, selectedProfileId]
  );

  const selectedCreatorProfile = useMemo(
    () => creatorProfiles.find((p) => p.id === selectedProfileId) ?? null,
    [creatorProfiles, selectedProfileId]
  );

  const value = useMemo<InstagramProfileContextValue>(
    () => ({
      connections,
      creatorProfiles,
      profileOptions,
      selectedProfileId,
      setSelectedProfileId,
      selectedProfile,
      selectedConnection,
      selectedCreatorProfile,
      loading,
      error,
      reloadProfiles,
    }),
    [
      connections,
      creatorProfiles,
      profileOptions,
      selectedProfileId,
      setSelectedProfileId,
      selectedProfile,
      selectedConnection,
      selectedCreatorProfile,
      loading,
      error,
      reloadProfiles,
    ]
  );

  return (
    <InstagramProfileContext.Provider value={value}>
      {children}
    </InstagramProfileContext.Provider>
  );
}

export function useInstagramProfile(): InstagramProfileContextValue {
  const ctx = useContext(InstagramProfileContext);
  if (!ctx) {
    throw new Error(
      "useInstagramProfile must be used inside InstagramProfileProvider."
    );
  }
  return ctx;
}
