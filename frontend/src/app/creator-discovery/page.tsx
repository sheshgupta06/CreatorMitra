"use client";

import {
  Bookmark,
  Compass,
  ExternalLink,
  Info,
  Search,
  Trash2,
  UserPlus,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout } from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { formatCompactMetric } from "@/lib/dashboard-helpers";
import { hikerapiApi } from "@/lib/hikerapi-api";
import { getPublicProfileErrorMessage, validateInstagramUsername } from "@/lib/hikerapi-connection-ui";
import {
  modulesApi,
  type DiscoveryCreatorItem,
  type SavedDiscoveryCreator,
} from "@/lib/modules-api";

export default function CreatorDiscoveryPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "brand", "admin"]}>
      <CreatorDiscoveryWorkspace />
    </ProtectedRoute>
  );
}

function CreatorDiscoveryWorkspace() {
  const [searchQuery, setSearchQuery] = useState("");
  const [queryInput, setQueryInput] = useState("");
  const [nicheFilter, setNicheFilter] = useState("");
  const [followersFilter, setFollowersFilter] = useState<"any" | "1k" | "10k" | "100k">("any");
  const [lookupUsername, setLookupUsername] = useState("");

  const [results, setResults] = useState<DiscoveryCreatorItem[]>([]);
  const [savedList, setSavedList] = useState<SavedDiscoveryCreator[]>([]);
  const [limitationNotice, setLimitationNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [lookingUp, setLookingUp] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [brokenImages, setBrokenImages] = useState<Record<string, boolean>>({});

  const loadDiscovery = useCallback(async () => {
    setLoading(true);
    setError(null);
    const minFollowers =
      followersFilter === "1k"
        ? 1000
        : followersFilter === "10k"
          ? 10000
          : followersFilter === "100k"
            ? 100000
            : undefined;

    const [searchRes, savedRes] = await Promise.allSettled([
      modulesApi.searchDiscovery({
        q: queryInput.trim() || searchQuery.trim() || undefined,
        niche: nicheFilter.trim() || undefined,
        min_followers: minFollowers,
      }),
      modulesApi.listSavedDiscovery(),
    ]);

    if (searchRes.status === "fulfilled") {
      setResults(searchRes.value.items);
      setLimitationNotice(searchRes.value.limitation_notice);
    } else {
      setError(
        searchRes.reason instanceof ApiClientError
          ? searchRes.reason.message
          : "Failed to search creator profiles."
      );
    }

    if (savedRes.status === "fulfilled") {
      setSavedList(savedRes.value.items);
    }

    setLoading(false);
  }, [queryInput, searchQuery, nicheFilter, followersFilter]);

  useEffect(() => {
    void loadDiscovery();
  }, [loadDiscovery]);

  const handleExactLookup = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validation = validateInstagramUsername(lookupUsername);
    if (validation) {
      setError(validation);
      return;
    }
    setLookingUp(true);
    setError(null);
    setNotice(null);
    try {
      const res = await hikerapiApi.lookupPublicProfile(lookupUsername.trim());
      setLookupUsername("");
      setNotice(
        `Public profile @${res.profile.username ?? lookupUsername.trim()} fetched and added to your searchable creator pool.`
      );
      await loadDiscovery();
    } catch (err) {
      setError(getPublicProfileErrorMessage(err));
    } finally {
      setLookingUp(false);
    }
  };

  const handleSaveCreator = async (creator: DiscoveryCreatorItem) => {
    setError(null);
    try {
      await modulesApi.saveDiscoveryCreator(creator);
      setNotice(`Saved @${creator.username} to your Discovery list.`);
      await loadDiscovery();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to save creator."
      );
    }
  };

  const handleRemoveSaved = async (savedId: string, username: string) => {
    setError(null);
    try {
      await modulesApi.deleteSavedDiscovery(savedId);
      setNotice(`Removed @${username} from your Discovery list.`);
      await loadDiscovery();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to remove saved creator."
      );
    }
  };

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={[]}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#EFEBFB] text-[#7C3AED]">
              <Compass className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                Creator Discovery
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Search and bookmark real public Instagram profiles retrieved through supported
                CreatorMitra data sources.
              </p>
            </div>
          </div>

          <span className="inline-flex items-center gap-1.5 rounded-xl border border-[#E5DDFB] bg-white px-3 py-2 text-xs font-medium text-[#4F476E]">
            <Info className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
            Public Data Only · No Fictional Creators
          </span>
        </div>

        {limitationNotice ? (
          <StatusAlert
            tone="info"
            title="Public Discovery Scope"
            description={limitationNotice}
          />
        ) : null}

        {error ? <StatusAlert tone="error" title="Discovery Error" description={error} /> : null}
        {notice ? <StatusAlert tone="success" title="Updated" description={notice} /> : null}

        <div className="grid grid-cols-1 gap-4 rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:grid-cols-12">
          <div className="lg:col-span-5">
            <label
              htmlFor="discovery-filter-q"
              className="block text-xs font-semibold text-[#2A1F4D]"
            >
              Filter Saved &amp; Imported Creators
            </label>
            <div className="relative mt-1.5">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#7E7699]"
                aria-hidden="true"
              />
              <input
                id="discovery-filter-q"
                type="text"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
                placeholder="Search by username, name, or niche..."
                className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] pl-9 pr-3 text-xs text-[#17112E]"
              />
            </div>
          </div>

          <div className="lg:col-span-3">
            <label
              htmlFor="discovery-niche"
              className="block text-xs font-semibold text-[#2A1F4D]"
            >
              Niche / Category
            </label>
            <input
              id="discovery-niche"
              type="text"
              value={nicheFilter}
              onChange={(e) => setNicheFilter(e.target.value)}
              placeholder="e.g. Tech, Education"
              className="mt-1.5 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs text-[#17112E]"
            />
          </div>

          <div className="lg:col-span-4">
            <label
              htmlFor="discovery-followers"
              className="block text-xs font-semibold text-[#2A1F4D]"
            >
              Followers Range
            </label>
            <select
              id="discovery-followers"
              value={followersFilter}
              onChange={(e) =>
                setFollowersFilter(e.target.value as "any" | "1k" | "10k" | "100k")
              }
              className="mt-1.5 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium text-[#17112E]"
            >
              <option value="any">Any Followers Count</option>
              <option value="1k">1,000+ Followers</option>
              <option value="10k">10,000+ Followers</option>
              <option value="100k">100,000+ Followers</option>
            </select>
          </div>

          <form
            onSubmit={(e) => void handleExactLookup(e)}
            className="flex flex-col gap-2 border-t border-[#EFEBFB] pt-3 sm:flex-row sm:items-center lg:col-span-12"
          >
            <span className="text-xs font-semibold text-[#2A1F4D]">
              Lookup Public Username via HikerAPI:
            </span>
            <input
              type="text"
              value={lookupUsername}
              onChange={(e) => setLookupUsername(e.target.value)}
              placeholder="exact_username (without @)"
              className="h-9 flex-1 rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs"
            />
            <Button type="submit" variant="primary" size="sm" disabled={lookingUp}>
              <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
              {lookingUp ? "Looking up..." : "Fetch Public Creator"}
            </Button>
          </form>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <section className="space-y-3 lg:col-span-8">
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              {results.length} Real Creator{results.length === 1 ? "" : "s"} Found
            </h2>

            {loading ? (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {[1, 2].map((i) => (
                  <div key={i} className="h-44 animate-pulse rounded-2xl bg-white" />
                ))}
              </div>
            ) : results.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-white p-8 text-center">
                <p className="font-sans text-sm font-semibold text-[#17112E]">
                  No matching creators in your workspace pool
                </p>
                <p className="mt-1 text-xs text-[#645B84]">
                  Use &ldquo;Fetch Public Creator&rdquo; above to look up a real Instagram username.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {results.map((creator) => {
                  const key = creator.username;
                  const showFallback = !creator.profile_picture_url || brokenImages[key];

                  return (
                    <div
                      key={creator.creator_profile_id ?? creator.username}
                      className="rounded-2xl border border-[#EAE5FB] bg-white p-4 shadow-[0_6px_22px_rgba(31,18,68,0.04)]"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-3">
                          {showFallback ? (
                            <span className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#EC4899] text-sm font-bold text-white">
                              {creator.username.slice(0, 2).toUpperCase()}
                            </span>
                          ) : (
                            <Image
                              src={creator.profile_picture_url ?? ""}
                              alt={`@${creator.username}`}
                              width={48}
                              height={48}
                              unoptimized
                              loader={({ src }) => src}
                              referrerPolicy="no-referrer"
                              onError={() =>
                                setBrokenImages((prev) => ({ ...prev, [key]: true }))
                              }
                              className="h-12 w-12 shrink-0 rounded-full border border-[#E5DDFB] object-cover"
                            />
                          )}
                          <div className="min-w-0">
                            <p className="truncate font-sans text-sm font-bold text-[#17112E]">
                              @{creator.username}
                            </p>
                            <p className="truncate text-xs text-[#645B84]">
                              {creator.full_name || "Public Creator"}
                            </p>
                            {creator.niche ? (
                              <span className="mt-1 inline-block rounded-full bg-[#EFEBFB] px-2 py-0.5 text-[10px] font-semibold text-[#5B21B6]">
                                {creator.niche}
                              </span>
                            ) : null}
                          </div>
                        </div>

                        <span className="rounded-full bg-[#FAF8FF] px-2 py-0.5 text-[10px] font-semibold text-[#645B84]">
                          Public Data
                        </span>
                      </div>

                      <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-[#F4F0FC] pt-3 text-center text-xs">
                        <div>
                          <dt className="text-[10px] text-[#6B6488]">Followers</dt>
                          <dd className="font-bold text-[#17112E] tabular-nums">
                            {formatCompactMetric(creator.followers_count) ?? "—"}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-[10px] text-[#6B6488]">Following</dt>
                          <dd className="font-bold text-[#17112E] tabular-nums">
                            {formatCompactMetric(creator.following_count) ?? "—"}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-[10px] text-[#6B6488]">Posts</dt>
                          <dd className="font-bold text-[#17112E] tabular-nums">
                            {formatCompactMetric(creator.media_count) ?? "—"}
                          </dd>
                        </div>
                      </dl>

                      <div className="mt-3 flex flex-wrap gap-2">
                        <a
                          href={creator.profile_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg border border-[#E5DDFB] px-2.5 py-1.5 text-xs font-semibold text-[#241B44] hover:bg-[#FAF8FF]"
                        >
                          View Profile
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                        {creator.creator_profile_id ? (
                          <Link
                            href={`/profile-intelligence?profileId=${creator.creator_profile_id}`}
                            className="inline-flex flex-1 items-center justify-center rounded-lg bg-[#6D28D9] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#5B21B6]"
                          >
                            Analyze
                          </Link>
                        ) : null}
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={creator.is_saved}
                          onClick={() => void handleSaveCreator(creator)}
                        >
                          <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
                          {creator.is_saved ? "Saved" : "Save"}
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          <aside className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              Saved Discovery List ({savedList.length})
            </h2>
            <p className="text-xs text-[#645B84]">
              Persisted in PostgreSQL per CreatorMitra user
            </p>

            <div className="mt-3.5 space-y-2.5">
              {savedList.length === 0 ? (
                <p className="rounded-xl bg-[#FAF8FF] p-4 text-xs text-[#645B84]">
                  No creators saved yet. Click &ldquo;Save&rdquo; on any discovered creator card.
                </p>
              ) : (
                savedList.map((saved) => (
                  <div
                    key={saved.id}
                    className="flex items-center justify-between gap-2 rounded-xl border border-[#EFEBFB] bg-[#FCFBFF] p-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-xs font-bold text-[#17112E]">
                        @{saved.username}
                      </p>
                      <p className="text-[11px] text-[#645B84] tabular-nums">
                        {formatCompactMetric(saved.followers_count) ?? "—"} followers
                      </p>
                    </div>
                    <button
                      type="button"
                      aria-label={`Remove @${saved.username}`}
                      onClick={() => void handleRemoveSaved(saved.id, saved.username)}
                      className="rounded p-1 text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </aside>
        </div>
      </div>
    </DashboardLayout>
  );
}
