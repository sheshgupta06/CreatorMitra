"use client";

import {
  CheckCircle2,
  ExternalLink,
  Instagram,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Button, StatusAlert } from "@/components/ui";
import { cn } from "@/lib/cn";
import { formatCompactMetric, formatRelativeSyncTime } from "@/lib/dashboard-helpers";
import { hikerapiApi } from "@/lib/hikerapi-api";
import {
  getPublicProfileErrorMessage,
  validateInstagramUsername,
} from "@/lib/hikerapi-connection-ui";
import type { HikerAPIConnection } from "@/lib/hikerapi-types";

interface InstagramAccountCardProps {
  connections: HikerAPIConnection[];
  selectedProfileId: string | null;
  loading: boolean;
  loadError: string | null;
  onSelectProfile: (profileId: string) => void;
  onConnectionsChanged: () => Promise<void>;
}

export function InstagramAccountCard({
  connections,
  selectedProfileId,
  loading,
  loadError,
  onSelectProfile,
  onConnectionsChanged,
}: InstagramAccountCardProps) {
  const [importOpen, setImportOpen] = useState(false);
  const [username, setUsername] = useState("");
  const [usernameError, setUsernameError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [syncingUsername, setSyncingUsername] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);
  const [confirmDisconnectId, setConfirmDisconnectId] = useState<string | null>(null);
  const [disconnectingId, setDisconnectingId] = useState<string | null>(null);
  const [brokenImages, setBrokenImages] = useState<Record<string, boolean>>({});

  const handleImportSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validationError = validateInstagramUsername(username);
    setUsernameError(validationError);
    if (validationError) {
      return;
    }

    setImporting(true);
    setActionError(null);
    setActionNotice(null);
    try {
      const response = await hikerapiApi.lookupPublicProfile(username.trim());
      setUsername("");
      setImportOpen(false);
      setActionNotice(
        `Public profile @${response.profile.username ?? username.trim()} imported and saved.`
      );
      await onConnectionsChanged();
      onSelectProfile(response.stored_profile_id);
    } catch (error) {
      setActionError(getPublicProfileErrorMessage(error));
    } finally {
      setImporting(false);
    }
  };

  const handleRefreshSync = async (connection: HikerAPIConnection) => {
    setSyncingUsername(connection.username);
    setOpenMenuId(null);
    setActionError(null);
    setActionNotice(null);
    try {
      await hikerapiApi.lookupPublicProfile(connection.username);
      setActionNotice(`Refreshed public snapshot for @${connection.username}.`);
      await onConnectionsChanged();
    } catch (error) {
      // Do not disconnect on sync failure; keep saved profile intact.
      setActionError(
        `Sync failed for @${connection.username}: ${getPublicProfileErrorMessage(error)} Saved profile remains intact.`
      );
    } finally {
      setSyncingUsername(null);
    }
  };

  const handleDisconnect = async (connection: HikerAPIConnection) => {
    setDisconnectingId(connection.profile_id);
    setActionError(null);
    setActionNotice(null);
    try {
      await hikerapiApi.disconnectConnection(connection.profile_id);
      setConfirmDisconnectId(null);
      setOpenMenuId(null);
      setActionNotice(`Disconnected @${connection.username}. Historical analytics remain preserved.`);
      await onConnectionsChanged();
    } catch (error) {
      setActionError(getPublicProfileErrorMessage(error));
    } finally {
      setDisconnectingId(null);
    }
  };

  return (
    <section
      id="instagram-accounts"
      className="flex flex-col rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]"
    >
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
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              Instagram Accounts
            </h2>
            <p className="text-xs text-[#645B84]">
              Saved public Instagram profiles (not Meta OAuth verified)
            </p>
          </div>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={() => {
            setImportOpen((prev) => !prev);
            setUsernameError(null);
            setActionError(null);
          }}
          className="rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-3.5 text-xs font-semibold shadow-sm hover:opacity-95"
        >
          {importOpen ? (
            <>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              Cancel
            </>
          ) : (
            <>
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Import Public Profile
            </>
          )}
        </Button>
      </div>

      {importOpen ? (
        <form
          onSubmit={(event) => void handleImportSubmit(event)}
          className="mt-4 rounded-xl border border-[#E5DDFB] bg-[#FAF8FF] p-3.5"
          noValidate
        >
          <label
            htmlFor="dashboard-ig-import"
            className="block text-xs font-semibold text-[#2A1F4D]"
          >
            Public Instagram username
          </label>
          <div className="mt-1.5 flex flex-col gap-2 sm:flex-row">
            <input
              id="dashboard-ig-import"
              type="text"
              value={username}
              onChange={(event) => {
                setUsername(event.target.value);
                setUsernameError(null);
              }}
              placeholder="e.g. creator_handle (without @)"
              disabled={importing}
              className="h-9 flex-1 rounded-lg border border-[#DCD2F9] bg-white px-3 text-sm text-[#17112E] placeholder:text-[#8E86A8] focus:border-[#8B5CF6] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/20"
            />
            <Button type="submit" variant="primary" size="sm" disabled={importing}>
              {importing ? "Importing..." : "Fetch & Save"}
            </Button>
          </div>
          {usernameError ? (
            <p className="mt-1.5 text-xs font-medium text-rose-700">{usernameError}</p>
          ) : (
            <p className="mt-1.5 text-[11px] text-[#6C638B]">
              Imports public profile metadata only. Ownership is not verified.
            </p>
          )}
        </form>
      ) : null}

      {actionError ? (
        <div className="mt-3">
          <StatusAlert tone="warning" title="Sync Notice" description={actionError} />
        </div>
      ) : null}

      {actionNotice ? (
        <div className="mt-3">
          <StatusAlert tone="success" title="Updated" description={actionNotice} />
        </div>
      ) : null}

      {loadError ? (
        <div className="mt-3">
          <StatusAlert
            tone="error"
            title="Unable to load saved profiles"
            description={loadError}
          />
        </div>
      ) : null}

      <div className="mt-4 space-y-3">
        {loading ? (
          <div className="space-y-3 rounded-2xl border border-[#EFEBFB] bg-[#FCFBFF] p-4">
            <div className="flex items-center gap-3">
              <div className="h-12 w-12 animate-pulse rounded-full bg-[#EAE3FA]" />
              <div className="flex-1 space-y-2">
                <div className="h-4 w-36 animate-pulse rounded bg-[#EAE3FA]" />
                <div className="h-3 w-24 animate-pulse rounded bg-[#F2EEFC]" />
              </div>
            </div>
            <div className="grid grid-cols-4 gap-2 pt-2">
              <div className="h-10 animate-pulse rounded-xl bg-[#F2EEFC]" />
              <div className="h-10 animate-pulse rounded-xl bg-[#F2EEFC]" />
              <div className="h-10 animate-pulse rounded-xl bg-[#F2EEFC]" />
              <div className="h-10 animate-pulse rounded-xl bg-[#F2EEFC]" />
            </div>
          </div>
        ) : connections.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-5 text-center">
            <p className="font-sans text-sm font-semibold text-[#241B44]">
              No public Instagram profile imported yet
            </p>
            <p className="mt-1 text-xs text-[#645B84]">
              Import a public Instagram username to populate your profile overview and metrics.
            </p>
            <div className="mt-3 flex justify-center">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setImportOpen(true)}
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Import Public Profile
              </Button>
            </div>
          </div>
        ) : (
          connections.map((connection) => {
            const isSelected = connection.profile_id === selectedProfileId;
            const isSyncing = syncingUsername === connection.username;
            const showFallbackAvatar =
              !connection.profile_picture_url || brokenImages[connection.profile_id];
            const followers = formatCompactMetric(connection.follower_count) ?? "—";
            const following = formatCompactMetric(connection.following_count) ?? "—";
            const posts = formatCompactMetric(connection.media_count) ?? "—";

            return (
              <div
                key={connection.profile_id}
                className={cn(
                  "rounded-2xl border p-4 transition",
                  isSelected
                    ? "border-[#CBB8FA] bg-gradient-to-br from-[#FCFBFF] to-[#F6F2FF]"
                    : "border-[#EFEBFB] bg-[#FCFBFF] hover:border-[#D9CEFA]"
                )}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <button
                    type="button"
                    onClick={() => onSelectProfile(connection.profile_id)}
                    className="flex min-w-0 flex-1 items-center gap-3 text-left"
                  >
                    {showFallbackAvatar ? (
                      <span className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#EC4899] text-sm font-bold text-white">
                        {connection.username.slice(0, 2).toUpperCase()}
                      </span>
                    ) : (
                      <Image
                        src={connection.profile_picture_url ?? ""}
                        alt={`${connection.full_name || connection.username} avatar`}
                        width={48}
                        height={48}
                        unoptimized
                        loader={({ src }) => src}
                        referrerPolicy="no-referrer"
                        onError={() =>
                          setBrokenImages((prev) => ({
                            ...prev,
                            [connection.profile_id]: true,
                          }))
                        }
                        className="h-12 w-12 shrink-0 rounded-full border border-[#E5DDFB] object-cover"
                      />
                    )}
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <p className="truncate font-sans text-sm font-bold text-[#17112E]">
                          {connection.full_name || `@${connection.username}`}
                        </p>
                        {isSelected ? (
                          <CheckCircle2
                            className="h-3.5 w-3.5 shrink-0 text-[#7C3AED]"
                            aria-label="Active profile in dashboard"
                          />
                        ) : null}
                      </div>
                      <p className="truncate text-xs text-[#645B84]">@{connection.username}</p>
                    </div>
                  </button>

                  <div className="relative flex items-center gap-2">
                    <span
                      title="Public profile import is not Meta OAuth ownership verification."
                      className={cn(
                        "inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
                        connection.connection_status === "connected"
                          ? "bg-[#EFEBFB] text-[#5B21B6]"
                          : "bg-slate-100 text-slate-600"
                      )}
                    >
                      {connection.connection_status === "connected"
                        ? "Public Snapshot"
                        : "Disconnected"}
                    </span>

                    <button
                      type="button"
                      aria-label={`Actions for @${connection.username}`}
                      aria-expanded={openMenuId === connection.profile_id}
                      onClick={() =>
                        setOpenMenuId((prev) =>
                          prev === connection.profile_id ? null : connection.profile_id
                        )
                      }
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#645B84] hover:bg-[#EDE9FE] hover:text-[#241B44]"
                    >
                      <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
                    </button>

                    {openMenuId === connection.profile_id ? (
                      <div
                        role="menu"
                        className="absolute right-0 top-9 z-20 w-48 rounded-xl border border-[#E5DDFB] bg-white p-1.5 shadow-lg"
                      >
                        <button
                          type="button"
                          disabled={isSyncing}
                          onClick={() => void handleRefreshSync(connection)}
                          className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-[#241B44] hover:bg-[#F5F1FF]"
                        >
                          <RefreshCw className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                          {isSyncing ? "Syncing..." : "Refresh Snapshot"}
                        </button>
                        <Link
                          href="/instagram-connect"
                          onClick={() => setOpenMenuId(null)}
                          className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-[#241B44] hover:bg-[#F5F1FF]"
                        >
                          <ExternalLink className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                          Open Instagram Connect
                        </Link>
                        {connection.connection_status === "connected" ? (
                          <button
                            type="button"
                            onClick={() => {
                              setConfirmDisconnectId(connection.profile_id);
                              setOpenMenuId(null);
                            }}
                            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-rose-700 hover:bg-rose-50"
                          >
                            <Trash2 className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                            Disconnect Profile
                          </button>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                </div>

                <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-[#EAE3FA] pt-3 sm:grid-cols-4">
                  <div>
                    <dt className="text-[11px] font-medium text-[#6B6488]">Followers</dt>
                    <dd className="mt-0.5 font-sans text-base font-bold text-[#17112E] tabular-nums">
                      {followers}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[11px] font-medium text-[#6B6488]">Following</dt>
                    <dd className="mt-0.5 font-sans text-base font-bold text-[#17112E] tabular-nums">
                      {following}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[11px] font-medium text-[#6B6488]">Posts</dt>
                    <dd className="mt-0.5 font-sans text-base font-bold text-[#17112E] tabular-nums">
                      {posts}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[11px] font-medium text-[#6B6488]">Last Sync</dt>
                    <dd className="mt-0.5 flex items-center gap-1.5 text-xs font-semibold text-[#2C214D]">
                      <span className="truncate">
                        {formatRelativeSyncTime(connection.last_synced_at)}
                      </span>
                      <button
                        type="button"
                        aria-label={`Sync @${connection.username}`}
                        disabled={isSyncing}
                        onClick={() => void handleRefreshSync(connection)}
                        className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-[#7C3AED] hover:bg-[#EDE9FE] disabled:opacity-50"
                      >
                        <RefreshCw
                          className={cn("h-3 w-3", isSyncing && "animate-spin")}
                          aria-hidden="true"
                        />
                      </button>
                    </dd>
                  </div>
                </dl>

                {confirmDisconnectId === connection.profile_id ? (
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-900">
                    <span>Disconnect @{connection.username}? Historical data stays saved.</span>
                    <div className="flex items-center gap-2">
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
                        className="border-rose-600 bg-rose-600 text-white hover:bg-rose-700 hover:text-white"
                        disabled={disconnectingId === connection.profile_id}
                        onClick={() => void handleDisconnect(connection)}
                      >
                        {disconnectingId === connection.profile_id
                          ? "Disconnecting..."
                          : "Confirm"}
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
  );
}
