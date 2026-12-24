"use client";

import {
  CheckCircle2,
  Database,
  Download,
  Info,
  Instagram,
  Layers,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout } from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { ApiClientError } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCompactMetric, formatRelativeSyncTime, formatShortDate } from "@/lib/dashboard-helpers";
import { hikerapiApi } from "@/lib/hikerapi-api";
import {
  getPublicProfileErrorMessage,
  validateInstagramUsername,
} from "@/lib/hikerapi-connection-ui";
import type { HikerAPIConnection } from "@/lib/hikerapi-types";
import { instagramApi } from "@/lib/instagram-api";
import type {
  InstagramAccountConnection,
  InstagramConfigStatus,
} from "@/lib/instagram-types";

export default function InstagramConnectPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <InstagramConnectWorkspace />
    </ProtectedRoute>
  );
}

function InstagramConnectWorkspace() {
  const {
    connections,
    selectedProfileId,
    setSelectedProfileId,
    selectedConnection,
    loading,
    error: loadError,
    reloadProfiles,
  } = useCreatorWorkspace();

  const [searchQuery, setSearchQuery] = useState("");
  const [username, setUsername] = useState("");
  const [usernameError, setUsernameError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [syncingContentId, setSyncingContentId] = useState<string | null>(null);
  const [confirmDisconnectId, setConfirmDisconnectId] = useState<string | null>(null);
  const [disconnectingId, setDisconnectingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [brokenImages, setBrokenImages] = useState<Record<string, boolean>>({});

  const [oauthStatus, setOauthStatus] = useState<InstagramConfigStatus | null>(null);
  const [officialAccounts, setOfficialAccounts] = useState<InstagramAccountConnection[]>([]);
  const [startingOAuth, setStartingOAuth] = useState(false);
  const [syncingOfficialId, setSyncingOfficialId] = useState<string | null>(null);

  const loadOfficialOAuth = useCallback(async () => {
    const [statusRes, accountsRes] = await Promise.allSettled([
      instagramApi.getStatus(),
      instagramApi.listAccounts(),
    ]);
    if (statusRes.status === "fulfilled") {
      setOauthStatus(statusRes.value);
    }
    if (accountsRes.status === "fulfilled") {
      setOfficialAccounts(accountsRes.value);
    }
  }, []);

  useEffect(() => {
    void loadOfficialOAuth();
  }, [loadOfficialOAuth]);

  const handleStartOfficialOAuth = async () => {
    setStartingOAuth(true);
    setActionError(null);
    try {
      const res = await instagramApi.startConnection();
      window.location.assign(res.authorization_url);
    } catch (err) {
      setActionError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to start official Meta Instagram OAuth."
      );
      setStartingOAuth(false);
    }
  };

  const handleSyncOfficialAccount = async (igUserId: string) => {
    setSyncingOfficialId(igUserId);
    setActionError(null);
    setActionSuccess(null);
    try {
      const res = await instagramApi.syncAccount(igUserId);
      await reloadProfiles();
      setSelectedProfileId(res.creator_profile_id);
      setActionSuccess(
        `Synced @${res.username} via official Instagram Graph API (${res.media_synced_count} media item(s)).`
      );
    } catch (err) {
      setActionError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to sync official Instagram Graph API data."
      );
    } finally {
      setSyncingOfficialId(null);
    }
  };

  const handleDisconnectOfficialAccount = async (igUserId: string) => {
    setActionError(null);
    try {
      await instagramApi.disconnectAccount(igUserId);
      await loadOfficialOAuth();
      setActionSuccess("Disconnected official Instagram OAuth account.");
    } catch (err) {
      setActionError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to disconnect official Instagram account."
      );
    }
  };

  const handleImport = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validation = validateInstagramUsername(username);
    setUsernameError(validation);
    if (validation) return;

    setImporting(true);
    setActionError(null);
    setActionSuccess(null);
    try {
      const response = await hikerapiApi.lookupPublicProfile(username.trim());
      setUsername("");
      await reloadProfiles();
      setSelectedProfileId(response.stored_profile_id);
      setActionSuccess(
        `Public snapshot for @${response.profile.username ?? username.trim()} imported and persisted.`
      );
    } catch (err) {
      setActionError(getPublicProfileErrorMessage(err));
    } finally {
      setImporting(false);
    }
  };

  const handleSyncNow = async (connection: HikerAPIConnection) => {
    setSyncingId(connection.profile_id);
    setActionError(null);
    setActionSuccess(null);
    try {
      await hikerapiApi.lookupPublicProfile(connection.username);
      await reloadProfiles();
      setActionSuccess(`Refreshed public snapshot for @${connection.username}.`);
    } catch (err) {
      setActionError(
        `Sync failed for @${connection.username}: ${getPublicProfileErrorMessage(err)} Profile remains saved.`
      );
    } finally {
      setSyncingId(null);
    }
  };

  const handleSyncContent = async (connection: HikerAPIConnection) => {
    setSyncingContentId(connection.profile_id);
    setActionError(null);
    setActionSuccess(null);
    try {
      const res = await hikerapiApi.syncContent(connection.profile_id);
      await reloadProfiles();
      setActionSuccess(
        `Synced ${res.synced_count} public post(s)/Reel(s) for @${connection.username}.`
      );
    } catch (err) {
      setActionError(
        `Content sync failed for @${connection.username}: ${getPublicProfileErrorMessage(err)} Saved profile remains intact.`
      );
    } finally {
      setSyncingContentId(null);
    }
  };

  const handleDisconnect = async (connection: HikerAPIConnection) => {
    setDisconnectingId(connection.profile_id);
    setActionError(null);
    setActionSuccess(null);
    try {
      await hikerapiApi.disconnectConnection(connection.profile_id);
      setConfirmDisconnectId(null);
      await reloadProfiles();
      setActionSuccess(
        `Disconnected @${connection.username}. Historical analytics remain preserved.`
      );
    } catch (err) {
      setActionError(getPublicProfileErrorMessage(err));
    } finally {
      setDisconnectingId(null);
    }
  };

  const filteredConnections = connections.filter((conn) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.trim().toLowerCase();
    return (
      conn.username.toLowerCase().includes(q) ||
      (conn.full_name ?? "").toLowerCase().includes(q)
    );
  });

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={[]}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <span
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-white shadow-sm"
              style={{
                background:
                  "linear-gradient(135deg, #F58529 0%, #DD2A7B 50%, #8134AF 100%)",
              }}
            >
              <Instagram className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                Instagram Connect
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Import public Instagram profiles to analyze content, performance, and AI growth
                opportunities. Public imports do not verify ownership or provide private Insights.
              </p>
            </div>
          </div>
        </div>

        {actionError ? (
          <StatusAlert tone="warning" title="Sync Notice" description={actionError} />
        ) : null}
        {actionSuccess ? (
          <StatusAlert tone="success" title="Profile Updated" description={actionSuccess} />
        ) : null}
        {loadError ? (
          <StatusAlert
            tone="error"
            title="Unable to load saved profiles"
            description={loadError}
          />
        ) : null}

        <section className="rounded-2xl border border-[#D8CCFA] bg-gradient-to-r from-[#FAF7FF] via-white to-[#FDF2F8] p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 className="font-sans text-base font-bold text-[#17112E]">
                  Official Instagram OAuth (Meta Graph API)
                </h2>
                <span
                  className={cn(
                    "rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
                    oauthStatus?.oauth_ready
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-amber-50 text-amber-800"
                  )}
                >
                  {oauthStatus?.oauth_ready ? "OAuth Ready" : "Config Incomplete"}
                </span>
              </div>
              <p className="text-xs text-[#5F577C]">
                Connect an Instagram Professional account via Meta Unified Login to access
                authorized Graph API profile, media, and Insights metrics.
              </p>
            </div>

            <Button
              variant="primary"
              size="sm"
              disabled={startingOAuth || !oauthStatus?.oauth_ready}
              onClick={() => void handleStartOfficialOAuth()}
              className="h-10 rounded-xl bg-gradient-to-r from-[#833AB4] via-[#E1306C] to-[#F77737] px-4 text-xs font-semibold text-white"
            >
              <Instagram className="h-3.5 w-3.5" aria-hidden="true" />
              {startingOAuth ? "Redirecting to Meta..." : "Connect Official Instagram"}
            </Button>
          </div>

          {officialAccounts.length > 0 ? (
            <div className="mt-4 space-y-2 border-t border-[#EFEBFB] pt-3">
              {officialAccounts.map((acct) => (
                <div
                  key={acct.account_id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EAE5FB] bg-white px-4 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-bold text-[#17112E]">@{acct.username}</p>
                    <p className="text-[#645B84]">
                      IG ID: {acct.instagram_user_id} · Status:{" "}
                      <span className="font-semibold capitalize text-[#5B21B6]">
                        {acct.connection_status}
                      </span>
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={syncingOfficialId === acct.instagram_user_id}
                      onClick={() => void handleSyncOfficialAccount(acct.instagram_user_id)}
                    >
                      <RefreshCw
                        className={cn(
                          "h-3.5 w-3.5",
                          syncingOfficialId === acct.instagram_user_id && "animate-spin"
                        )}
                        aria-hidden="true"
                      />
                      {syncingOfficialId === acct.instagram_user_id
                        ? "Syncing Graph API..."
                        : "Sync Graph API"}
                    </Button>
                    {acct.connection_status === "connected" ? (
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-rose-200 text-rose-700 hover:bg-rose-50"
                        onClick={() => void handleDisconnectOfficialAccount(acct.instagram_user_id)}
                      >
                        Disconnect
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          ) : null}
        </section>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="rounded-2xl border border-[#E3DAFA] bg-gradient-to-br from-[#F4EEFF] via-[#FBF9FF] to-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-5">
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              Import &amp; Analyze Instagram Profiles
            </h2>
            <ul className="mt-3 space-y-2 text-xs text-[#4F476E]">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-[#7C3AED]" aria-hidden="true" />
                Import any public Instagram profile by username
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-[#7C3AED]" aria-hidden="true" />
                Persist profiles across refresh and sessions in PostgreSQL
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-[#7C3AED]" aria-hidden="true" />
                Separate from Meta OAuth — never auto-disconnects on sync error
              </li>
            </ul>
          </div>

          <form
            onSubmit={(e) => void handleImport(e)}
            noValidate
            className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-7"
          >
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              Instagram Accounts
            </h2>
            <p className="mt-0.5 text-xs text-[#645B84]">
              Import a public Instagram profile to add it to your CreatorMitra workspace.
            </p>

            <div className="mt-4">
              <label
                htmlFor="ig-connect-username"
                className="block text-xs font-semibold text-[#2A1F4D]"
              >
                Public Instagram username
              </label>
              <div className="mt-1.5 flex flex-col gap-2.5 sm:flex-row">
                <div className="relative flex-1">
                  <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm font-semibold text-[#7E7699]">
                    @
                  </span>
                  <input
                    id="ig-connect-username"
                    type="text"
                    value={username}
                    onChange={(e) => {
                      setUsername(e.target.value);
                      setUsernameError(null);
                    }}
                    placeholder="creator_username"
                    disabled={importing}
                    className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] pl-8 pr-3 text-sm text-[#17112E] placeholder:text-[#8E86A8] focus:border-[#8B5CF6] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/20"
                  />
                </div>
                <Button
                  type="submit"
                  variant="primary"
                  disabled={importing}
                  className="h-10 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-4 text-xs font-semibold"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  {importing ? "Importing..." : "Import Public Profile"}
                </Button>
              </div>
              {usernameError ? (
                <p className="mt-1.5 text-xs font-medium text-rose-700">{usernameError}</p>
              ) : (
                <p className="mt-1.5 flex items-center gap-1.5 text-[11px] text-[#6C638B]">
                  <Info className="h-3.5 w-3.5 shrink-0 text-[#7C3AED]" aria-hidden="true" />
                  Enter only the username without @ or a profile URL. Public profile data only.
                </p>
              )}
            </div>
          </form>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-8">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[#F3EFFE] text-[#7C3AED]">
                  <Layers className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="font-sans text-base font-bold text-[#17112E]">
                    Saved Public Profiles
                  </h2>
                  <p className="text-xs text-[#645B84]">
                    Profiles you&apos;ve imported for analysis and tracking
                  </p>
                </div>
              </div>
              <span className="rounded-full bg-[#EFEBFB] px-3 py-1 text-xs font-semibold text-[#5B21B6]">
                Total Profiles: {connections.length}
              </span>
            </div>

            <div className="mt-4 space-y-3">
              {loading ? (
                <div className="space-y-3">
                  {[1, 2].map((i) => (
                    <div
                      key={i}
                      className="h-20 animate-pulse rounded-2xl border border-[#EFEBFB] bg-[#FAF8FF]"
                    />
                  ))}
                </div>
              ) : filteredConnections.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-8 text-center">
                  <p className="font-sans text-sm font-semibold text-[#241B44]">
                    No saved public profiles yet
                  </p>
                  <p className="mt-1 text-xs text-[#645B84]">
                    Use the form above to import a public Instagram username into your workspace.
                  </p>
                </div>
              ) : (
                filteredConnections.map((conn) => {
                  const isSelected = conn.profile_id === selectedProfileId;
                  const isSyncing = syncingId === conn.profile_id;
                  const showFallback =
                    !conn.profile_picture_url || brokenImages[conn.profile_id];

                  return (
                    <div
                      key={conn.profile_id}
                      className={cn(
                        "rounded-2xl border p-4 transition",
                        isSelected
                          ? "border-[#C4B5FD] bg-[#F8F5FF]"
                          : "border-[#EFEBFB] bg-[#FCFBFF] hover:border-[#D7CBFA]"
                      )}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-4">
                        <button
                          type="button"
                          onClick={() => setSelectedProfileId(conn.profile_id)}
                          className="flex min-w-0 items-center gap-3 text-left"
                        >
                          {showFallback ? (
                            <span className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#EC4899] text-sm font-bold text-white">
                              {conn.username.slice(0, 2).toUpperCase()}
                            </span>
                          ) : (
                            <Image
                              src={conn.profile_picture_url ?? ""}
                              alt={`@${conn.username}`}
                              width={48}
                              height={48}
                              unoptimized
                              loader={({ src }) => src}
                              referrerPolicy="no-referrer"
                              onError={() =>
                                setBrokenImages((prev) => ({
                                  ...prev,
                                  [conn.profile_id]: true,
                                }))
                              }
                              className="h-12 w-12 shrink-0 rounded-full border border-[#E5DDFB] object-cover"
                            />
                          )}
                          <div className="min-w-0">
                            <p className="truncate font-sans text-sm font-bold text-[#17112E]">
                              @{conn.username}
                            </p>
                            <p className="truncate text-xs text-[#645B84]">
                              {conn.full_name || "Public Instagram Profile"}
                            </p>
                          </div>
                        </button>

                        <div className="flex flex-wrap items-center gap-5 text-xs">
                          <div>
                            <p className="font-sans text-sm font-bold text-[#17112E] tabular-nums">
                              {formatCompactMetric(conn.follower_count) ?? "—"}
                            </p>
                            <p className="text-[#6B6488]">Followers</p>
                          </div>
                          <div>
                            <p className="font-sans text-sm font-bold text-[#17112E] tabular-nums">
                              {formatCompactMetric(conn.following_count) ?? "—"}
                            </p>
                            <p className="text-[#6B6488]">Following</p>
                          </div>
                          <div>
                            <p className="font-sans text-sm font-bold text-[#17112E] tabular-nums">
                              {formatCompactMetric(conn.media_count) ?? "—"}
                            </p>
                            <p className="text-[#6B6488]">Posts</p>
                          </div>
                          <div>
                            <p className="font-semibold text-[#2C214D]">
                              {formatRelativeSyncTime(conn.last_synced_at)}
                            </p>
                            <p className="text-[#6B6488]">Last Sync</p>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={isSyncing}
                            onClick={() => void handleSyncNow(conn)}
                          >
                            <RefreshCw
                              className={cn("h-3.5 w-3.5", isSyncing && "animate-spin")}
                              aria-hidden="true"
                            />
                            {isSyncing ? "Syncing..." : "Sync Profile"}
                          </Button>

                          <Button
                            variant="outline"
                            size="sm"
                            disabled={syncingContentId === conn.profile_id}
                            onClick={() => void handleSyncContent(conn)}
                          >
                            <Download className="h-3.5 w-3.5" aria-hidden="true" />
                            {syncingContentId === conn.profile_id
                              ? "Syncing Media..."
                              : "Sync Content"}
                          </Button>

                          {conn.connection_status === "connected" ? (
                            <Button
                              variant="outline"
                              size="sm"
                              className="border-rose-200 text-rose-700 hover:bg-rose-50"
                              onClick={() => setConfirmDisconnectId(conn.profile_id)}
                            >
                              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                              Disconnect
                            </Button>
                          ) : (
                            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600">
                              Disconnected
                            </span>
                          )}
                        </div>
                      </div>

                      {confirmDisconnectId === conn.profile_id ? (
                        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-900">
                          <span>
                            Disconnect @{conn.username}? Historical data will remain preserved.
                          </span>
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setConfirmDisconnectId(null)}
                            >
                              Cancel
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              className="border-rose-600 bg-rose-600 text-white hover:bg-rose-700"
                              disabled={disconnectingId === conn.profile_id}
                              onClick={() => void handleDisconnect(conn)}
                            >
                              {disconnectingId === conn.profile_id
                                ? "Disconnecting..."
                                : "Confirm Disconnect"}
                            </Button>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  );
                })
              )}
            </div>
          </section>

          <aside className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
            <div className="flex items-center gap-2.5">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[#F3EFFE] text-[#7C3AED]">
                <Database className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <h2 className="font-sans text-base font-bold text-[#17112E]">
                  Profile Details
                </h2>
                <p className="text-xs text-[#645B84]">Provenance &amp; data freshness</p>
              </div>
            </div>

            {selectedConnection ? (
              <div className="mt-4 space-y-3 text-xs">
                <div className="rounded-xl border border-[#EFEBFB] bg-[#FAF8FF] p-3">
                  <p className="font-semibold text-[#17112E]">
                    @{selectedConnection.username}
                  </p>
                  <p className="mt-0.5 text-[#645B84]">
                    Status:{" "}
                    <span className="font-semibold text-[#5B21B6]">
                      {selectedConnection.connection_status === "connected"
                        ? "Public Snapshot Saved"
                        : "Disconnected"}
                    </span>
                  </p>
                </div>

                <dl className="space-y-2 rounded-xl border border-[#EFEBFB] p-3">
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#6B6488]">Source Provider</dt>
                    <dd className="font-semibold text-[#17112E]">
                      {selectedConnection.provenance.external_source_ref}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#6B6488]">Data Freshness</dt>
                    <dd className="font-semibold capitalize text-[#17112E]">
                      {selectedConnection.provenance.data_freshness}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#6B6488]">Last Sync</dt>
                    <dd className="font-semibold text-[#17112E]">
                      {selectedConnection.last_synced_at
                        ? formatShortDate(selectedConnection.last_synced_at)
                        : "Never"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#6B6488]">Ownership Verified</dt>
                    <dd className="font-semibold text-amber-700">No (Public Import)</dd>
                  </div>
                </dl>

                <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 text-[11px] leading-relaxed text-amber-900">
                  <div className="flex items-start gap-2">
                    <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>
                      Public profile imports include follower/following/post counts and public
                      metadata. Official Meta OAuth Insights are not active.
                    </span>
                  </div>
                </div>

                <Link href={`/profile-intelligence?profileId=${selectedConnection.profile_id}`}>
                  <Button variant="primary" size="sm" className="mt-1 w-full">
                    Open Profile Intelligence →
                  </Button>
                </Link>
              </div>
            ) : (
              <p className="mt-4 rounded-xl bg-[#FAF8FF] p-4 text-xs text-[#645B84]">
                Select or import a public profile to inspect its provenance and sync details.
              </p>
            )}
          </aside>
        </div>
      </div>
    </DashboardLayout>
  );
}
