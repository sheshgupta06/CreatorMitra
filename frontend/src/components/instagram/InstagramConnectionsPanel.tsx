"use client";

import { Instagram, Search } from "lucide-react";
import Image from "next/image";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  LoadingState,
  StatusAlert,
  TextField,
} from "@/components/ui";
import { hikerapiApi } from "@/lib/hikerapi-api";
import {
  getPublicProfileErrorMessage,
  getPublicProfileSourceLabel,
  getPublicProfileState,
  validateInstagramUsername,
} from "@/lib/hikerapi-connection-ui";
import type {
  HikerAPIConnection,
  HikerAPIPublicProfileResponse,
} from "@/lib/hikerapi-types";

export function InstagramConnectionsPanel() {
  const [username, setUsername] = useState("");
  const [usernameError, setUsernameError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [connectError, setConnectError] = useState<string | null>(null);
  const [result, setResult] = useState<HikerAPIPublicProfileResponse | null>(null);
  const [connections, setConnections] = useState<HikerAPIConnection[]>([]);
  const [loadingConnections, setLoadingConnections] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pendingDisconnect, setPendingDisconnect] = useState<HikerAPIConnection | null>(null);
  const [disconnectingId, setDisconnectingId] = useState<string | null>(null);
  const [syncFailed, setSyncFailed] = useState(false);

  const loadConnections = useCallback(async () => {
    setLoadingConnections(true);
    setLoadError(null);
    try {
      const response = await hikerapiApi.listConnections();
      setConnections(response.items);
    } catch (error) {
      setLoadError(getPublicProfileErrorMessage(error));
    } finally {
      setLoadingConnections(false);
    }
  }, []);

  useEffect(() => {
    void loadConnections();
  }, [loadConnections]);

  const connectInstagram = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validationError = validateInstagramUsername(username);
    setUsernameError(validationError);
    if (validationError) {
      return;
    }

    setLoading(true);
    setConnectError(null);
    setResult(null);
    setSyncFailed(false);
    try {
      const response = await hikerapiApi.lookupPublicProfile(username.trim());
      setResult(response);
      await loadConnections();
    } catch (error) {
      setConnectError(getPublicProfileErrorMessage(error));
      setSyncFailed(true);
    } finally {
      setLoading(false);
    }
  };

  const disconnectConnection = async (connection: HikerAPIConnection) => {
    setDisconnectingId(connection.profile_id);
    setConnectError(null);
    try {
      await hikerapiApi.disconnectConnection(connection.profile_id);
      setPendingDisconnect(null);
      await loadConnections();
    } catch (error) {
      setConnectError(getPublicProfileErrorMessage(error));
    } finally {
      setDisconnectingId(null);
    }
  };

  const profile = result?.profile ?? null;
  const profilePicture = profile?.profile_pic_url_hd || profile?.profile_pic_url || null;
  const profileState = profile ? getPublicProfileState(profile) : null;
  const sourceLabel = result
    ? getPublicProfileSourceLabel(result.provenance.external_source_ref)
    : "PUBLIC_PROFILE";

  return (
    <Card id="instagram-connect" className="space-y-4">
      <CardHeader>
        <div className="flex items-start gap-3">
          <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-gradient text-white">
            <Instagram className="h-4 w-4" aria-hidden="true" />
          </span>
          <div className="space-y-1">
            <CardTitle>Instagram accounts</CardTitle>
            <CardDescription>
              Import a public Instagram profile through CreatorMitra&apos;s data service. This is
              separate from platform sign-in and is not official Instagram Insights.
            </CardDescription>
          </div>
        </div>
        <Badge tone="info">Public Instagram Data</Badge>
      </CardHeader>

      {connectError ? (
        <StatusAlert
          tone="error"
          title="Data Fetch Failed"
          description={connectError}
        />
      ) : null}

      {loadError ? (
        <StatusAlert
          tone="warning"
          title="Saved profiles unavailable"
          description={loadError}
        />
      ) : null}

      <form onSubmit={(event) => void connectInstagram(event)} className="space-y-3" noValidate>
        <TextField
          label="Public Instagram username"
          name="instagram_username"
          value={username}
          error={usernameError}
          hint="Enter only the username, without @ or a profile URL."
          placeholder="creator_username"
          autoComplete="off"
          disabled={loading}
          onChange={(event) => {
            setUsername(event.target.value);
            setUsernameError(null);
          }}
        />
        <Button variant="primary" size="sm" type="submit" disabled={loading}>
          <Search className="h-3.5 w-3.5" aria-hidden="true" />
          {loading ? "Looking up profile..." : "Connect Instagram"}
        </Button>
      </form>

      {loading ? <LoadingState label="Fetching public Instagram profile..." /> : null}

      {loadingConnections ? (
        <LoadingState label="Restoring saved public profile connections..." />
      ) : null}

      {syncFailed ? (
        <StatusAlert
          tone="warning"
          title="Sync failed"
          description="The data refresh failed. Existing saved connections remain connected."
        />
      ) : null}

      {result && profile ? (
        <div className="space-y-3 rounded-lg border border-borderSubtle bg-surface p-4">
          <div className="flex items-start gap-3">
            {profilePicture ? (
              <Image
                src={profilePicture}
                alt=""
                width={72}
                height={72}
                unoptimized
                loader={({ src }) => src}
                className="h-[72px] w-[72px] rounded-full object-cover"
              />
            ) : (
              <span className="inline-flex h-[72px] w-[72px] items-center justify-center rounded-full bg-muted text-lg font-semibold text-ink-secondary">
                @{profile.username?.slice(0, 1) || "?"}
              </span>
            )}
            <div className="min-w-0 flex-1">
              <p className="truncate font-semibold text-ink-primary">
                {profile.full_name || `@${profile.username}`}
              </p>
              <p className="text-sm text-ink-secondary">@{profile.username}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge tone="success">{sourceLabel}</Badge>
                {profile.is_verified ? <Badge tone="info">Verified profile</Badge> : null}
              </div>
            </div>
          </div>

          {profileState === "private" ? (
            <StatusAlert
              tone="warning"
              title="Private profile"
              description="This profile is private. Available public metadata is limited."
            />
          ) : (
            <StatusAlert
              tone="success"
              title="Public profile imported"
              description="The profile snapshot was stored with PUBLIC_PROFILE provenance."
            />
          )}

          <dl className="grid grid-cols-3 gap-2 text-center text-sm">
            <div className="rounded-lg bg-muted p-2">
              <dt className="text-xs text-ink-secondary">Followers</dt>
              <dd className="font-semibold text-ink-primary">
                {profile.follower_count?.toLocaleString() ?? "Unavailable"}
              </dd>
            </div>
            <div className="rounded-lg bg-muted p-2">
              <dt className="text-xs text-ink-secondary">Following</dt>
              <dd className="font-semibold text-ink-primary">
                {profile.following_count?.toLocaleString() ?? "Unavailable"}
              </dd>
            </div>
            <div className="rounded-lg bg-muted p-2">
              <dt className="text-xs text-ink-secondary">Posts</dt>
              <dd className="font-semibold text-ink-primary">
                {profile.media_count?.toLocaleString() ?? "Unavailable"}
              </dd>
            </div>
          </dl>

          <p className="text-xs text-ink-secondary">
            Public profile data only — not official Instagram Insights or Meta OAuth account data.
          </p>
        </div>
      ) : null}

      {connections.length > 0 ? (
        <div className="space-y-3">
          <p className="text-sm font-semibold text-ink-primary">Saved public profiles</p>
          {connections.map((connection) => (
            <div
              key={connection.profile_id}
              className="space-y-3 rounded-lg border border-borderSubtle bg-surface p-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-3">
                  {connection.profile_picture_url ? (
                    <Image
                      src={connection.profile_picture_url}
                      alt=""
                      width={48}
                      height={48}
                      unoptimized
                      loader={({ src }) => src}
                      className="h-12 w-12 rounded-full object-cover"
                    />
                  ) : (
                    <span className="inline-flex h-12 w-12 items-center justify-center rounded-full bg-muted text-sm font-semibold text-ink-secondary">
                      @{connection.username.slice(0, 1)}
                    </span>
                  )}
                  <div>
                    <p className="font-semibold text-ink-primary">
                      {connection.full_name || `@${connection.username}`}
                    </p>
                    <p className="text-sm text-ink-secondary">@{connection.username}</p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Badge tone="success">Connection: Connected</Badge>
                  <Badge tone={connection.sync_status === "synced" ? "info" : "warning"}>
                    Sync: {connection.sync_status === "synced" ? "Synced" : "Pending"}
                  </Badge>
                </div>
              </div>
              <dl className="grid grid-cols-3 gap-2 text-center text-sm">
                <div>
                  <dt className="text-xs text-ink-secondary">Followers</dt>
                  <dd>{connection.follower_count?.toLocaleString() ?? "Unavailable"}</dd>
                </div>
                <div>
                  <dt className="text-xs text-ink-secondary">Following</dt>
                  <dd>{connection.following_count?.toLocaleString() ?? "Unavailable"}</dd>
                </div>
                <div>
                  <dt className="text-xs text-ink-secondary">Posts</dt>
                  <dd>{connection.media_count?.toLocaleString() ?? "Unavailable"}</dd>
                </div>
              </dl>
              <Button
                variant="outline"
                size="sm"
                disabled={disconnectingId !== null}
                onClick={() => setPendingDisconnect(connection)}
              >
                Disconnect
              </Button>
            </div>
          ))}
        </div>
      ) : null}

      {pendingDisconnect ? (
        <div
          role="alertdialog"
          aria-modal="false"
          aria-labelledby="public-profile-disconnect-title"
          className="space-y-3 rounded-lg border border-amber-300 bg-amber-50 p-4"
        >
          <h3
            id="public-profile-disconnect-title"
            className="text-sm font-semibold text-amber-950"
          >
            Disconnect @{pendingDisconnect.username}?
          </h3>
          <p className="text-sm text-amber-900">
            This removes the connection. Historical profile and analytics data remain preserved.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={disconnectingId !== null}
              onClick={() => setPendingDisconnect(null)}
            >
              Keep connected
            </Button>
            <Button
              variant="primary"
              size="sm"
              disabled={disconnectingId !== null}
              onClick={() => void disconnectConnection(pendingDisconnect)}
            >
              {disconnectingId === pendingDisconnect.profile_id
                ? "Disconnecting..."
                : "Confirm disconnect"}
            </Button>
          </div>
        </div>
      ) : null}
    </Card>
  );
}
