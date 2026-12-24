"use client";

import {
  Calendar as CalendarIcon,
  ChevronLeft,
  ChevronRight,
  Clock,
  Edit3,
  Layers,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import {
  DashboardLayout,
  ProfileSelectorBar,
  StatCard,
} from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { ApiClientError } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import {
  modulesApi,
  type CalendarContentType,
  type CalendarEntry,
  type CalendarStatus,
} from "@/lib/modules-api";

const STATUS_BADGE_STYLES: Record<CalendarStatus, string> = {
  draft: "bg-amber-50 text-amber-800 border-amber-200",
  planned: "bg-sky-50 text-sky-800 border-sky-200",
  scheduled: "bg-[#EFEBFB] text-[#5B21B6] border-[#DDD3FA]",
  published: "bg-emerald-50 text-emerald-800 border-emerald-200",
};

export default function ContentCalendarPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "brand", "admin"]}>
      <ContentCalendarWorkspace />
    </ProtectedRoute>
  );
}

function ContentCalendarWorkspace() {
  const {
    profileOptions,
    selectedProfileId,
    setSelectedProfileId,
    loading: loadingProfiles,
  } = useCreatorWorkspace();

  const [searchQuery, setSearchQuery] = useState("");
  const [viewMode, setViewMode] = useState<"month" | "week">("month");
  const [cursorDate, setCursorDate] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [statusFilter, setStatusFilter] = useState<CalendarStatus | "all">("all");
  const [typeFilter, setTypeFilter] = useState<CalendarContentType | "all">("all");

  const [entries, setEntries] = useState<CalendarEntry[]>([]);
  const [counts, setCounts] = useState({
    total: 0,
    draft: 0,
    planned: 0,
    scheduled: 0,
    published: 0,
  });
  const [publishingNotice, setPublishingNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingEntry, setEditingEntry] = useState<CalendarEntry | null>(null);
  const [formTitle, setFormTitle] = useState("");
  const [formType, setFormType] = useState<CalendarContentType>("REEL");
  const [formStatus, setFormStatus] = useState<CalendarStatus>("planned");
  const [formDate, setFormDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [formTime, setFormTime] = useState("18:00");
  const [formNotes, setFormNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [importingIdeas, setImportingIdeas] = useState(false);

  const loadEntries = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await modulesApi.listCalendarEntries({
        creator_profile_id: selectedProfileId || undefined,
        status: statusFilter === "all" ? undefined : statusFilter,
        content_type: typeFilter === "all" ? undefined : typeFilter,
      });
      setEntries(res.items);
      setCounts(res.counts);
      setPublishingNotice(res.publishing_notice);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load calendar entries."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedProfileId, statusFilter, typeFilter]);

  useEffect(() => {
    void loadEntries();
  }, [loadEntries]);

  const openCreateModal = (defaultStatus: CalendarStatus = "planned", defaultDate?: string) => {
    setEditingEntry(null);
    setFormTitle("");
    setFormType("REEL");
    setFormStatus(defaultStatus);
    setFormDate(defaultDate ?? new Date().toISOString().slice(0, 10));
    setFormTime("18:00");
    setFormNotes("");
    setModalOpen(true);
  };

  const openEditModal = (entry: CalendarEntry) => {
    setEditingEntry(entry);
    setFormTitle(entry.title);
    setFormType(entry.content_type);
    setFormStatus(entry.status);
    setFormDate(entry.scheduled_date);
    setFormTime(entry.scheduled_time ? entry.scheduled_time.slice(0, 5) : "");
    setFormNotes(entry.caption_notes ?? "");
    setModalOpen(true);
  };

  const handleSaveEntry = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!formTitle.trim()) return;
    setSaving(true);
    setError(null);
    try {
      const timePayload = formTime ? `${formTime}:00` : null;
      if (editingEntry) {
        await modulesApi.updateCalendarEntry(editingEntry.id, {
          title: formTitle.trim(),
          content_type: formType,
          status: formStatus,
          scheduled_date: formDate,
          scheduled_time: timePayload,
          caption_notes: formNotes.trim() || null,
        });
        setNotice("Calendar entry updated.");
      } else {
        await modulesApi.createCalendarEntry({
          creator_profile_id: selectedProfileId,
          title: formTitle.trim(),
          content_type: formType,
          status: formStatus,
          scheduled_date: formDate,
          scheduled_time: timePayload,
          caption_notes: formNotes.trim() || null,
        });
        setNotice("Calendar entry saved to PostgreSQL.");
      }
      setModalOpen(false);
      await loadEntries();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to save entry.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteEntry = async (entryId: string) => {
    setError(null);
    try {
      await modulesApi.deleteCalendarEntry(entryId);
      setNotice("Calendar entry deleted.");
      await loadEntries();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to delete entry.");
    }
  };

  const handleImportIdeas = async () => {
    setImportingIdeas(true);
    setError(null);
    setNotice(null);
    try {
      const res = await modulesApi.importCalendarIdeas(selectedProfileId);
      setNotice(
        res.imported_count > 0
          ? `Imported ${res.imported_count} AI content idea(s) into your calendar.`
          : "No new AI content ideas found to import. Generate ideas in AI Growth Strategy first."
      );
      await loadEntries();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to import ideas.");
    } finally {
      setImportingIdeas(false);
    }
  };

  const calendarDays = useMemo(() => {
    const year = cursorDate.getFullYear();
    const month = cursorDate.getMonth();
    const firstDay = new Date(year, month, 1);
    const startOffset = firstDay.getDay();
    const start = new Date(year, month, 1 - startOffset);

    const cells: Date[] = [];
    const totalCells = viewMode === "week" ? 7 : 35;
    for (let i = 0; i < totalCells; i += 1) {
      const d = new Date(start);
      d.setDate(start.getDate() + i);
      cells.push(d);
    }
    return cells;
  }, [cursorDate, viewMode]);

  const filteredEntries = useMemo(() => {
    if (!searchQuery.trim()) return entries;
    const q = searchQuery.trim().toLowerCase();
    return entries.filter((e) => e.title.toLowerCase().includes(q));
  }, [entries, searchQuery]);

  const entriesByDate = useMemo(() => {
    const map = new Map<string, CalendarEntry[]>();
    for (const item of filteredEntries) {
      const list = map.get(item.scheduled_date) ?? [];
      list.push(item);
      map.set(item.scheduled_date, list);
    }
    return map;
  }, [filteredEntries]);

  const upcomingEntries = useMemo(() => {
    const todayIso = new Date().toISOString().slice(0, 10);
    return filteredEntries
      .filter((e) => e.scheduled_date >= todayIso && e.status !== "published")
      .slice(0, 5);
  }, [filteredEntries]);

  const monthLabel = cursorDate.toLocaleDateString("en-US", {
    month: "long",
    year: "numeric",
  });

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={[]}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#EFEBFB] text-[#7C3AED]">
              <CalendarIcon className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                Content Calendar
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Plan, organize, and reschedule your Instagram content inside CreatorMitra.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <ProfileSelectorBar
              profiles={profileOptions}
              selectedProfileId={selectedProfileId}
              onSelectProfile={setSelectedProfileId}
              loading={loadingProfiles}
            />
            <Button
              variant="primary"
              size="sm"
              onClick={() => openCreateModal("planned")}
              className="h-10 rounded-xl bg-gradient-to-r from-[#8B5CF6] via-[#A855F7] to-[#EC4899] px-4 text-xs font-semibold"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Create Content
            </Button>
          </div>
        </div>

        {publishingNotice ? (
          <StatusAlert
            tone="info"
            title="Planning & Scheduling Scope"
            description={publishingNotice}
          />
        ) : null}

        {error ? <StatusAlert tone="error" title="Calendar Error" description={error} /> : null}
        {notice ? <StatusAlert tone="success" title="Saved" description={notice} /> : null}

        <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
          <StatCard label="Total Content" value={counts.total} deltaPct={null} icon={CalendarIcon} loading={loading} />
          <StatCard label="Drafts" value={counts.draft} deltaPct={null} icon={Edit3} loading={loading} />
          <StatCard label="Planned" value={counts.planned} deltaPct={null} icon={Layers} loading={loading} />
          <StatCard label="Scheduled" value={counts.scheduled} deltaPct={null} icon={Clock} loading={loading} />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-xl border border-[#EAE5FB] bg-white p-1">
              <button
                type="button"
                onClick={() => setViewMode("month")}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-semibold transition",
                  viewMode === "month"
                    ? "bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-white"
                    : "text-[#5C5478]"
                )}
              >
                Month View
              </button>
              <button
                type="button"
                onClick={() => setViewMode("week")}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-semibold transition",
                  viewMode === "week"
                    ? "bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-white"
                    : "text-[#5C5478]"
                )}
              >
                Week View
              </button>
            </div>

            <div className="inline-flex items-center gap-2 rounded-xl border border-[#EAE5FB] bg-white px-2.5 py-1.5">
              <button
                type="button"
                aria-label="Previous month"
                onClick={() =>
                  setCursorDate(
                    (prev) => new Date(prev.getFullYear(), prev.getMonth() - 1, 1)
                  )
                }
                className="rounded p-1 hover:bg-[#FAF8FF]"
              >
                <ChevronLeft className="h-4 w-4 text-[#4F476E]" aria-hidden="true" />
              </button>
              <span className="min-w-[120px] text-center text-xs font-bold text-[#17112E]">
                {monthLabel}
              </span>
              <button
                type="button"
                aria-label="Next month"
                onClick={() =>
                  setCursorDate(
                    (prev) => new Date(prev.getFullYear(), prev.getMonth() + 1, 1)
                  )
                }
                className="rounded p-1 hover:bg-[#FAF8FF]"
              >
                <ChevronRight className="h-4 w-4 text-[#4F476E]" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as CalendarStatus | "all")}
              className="h-9 rounded-xl border border-[#E4DDF9] bg-white px-3 text-xs font-medium text-[#241B44]"
            >
              <option value="all">All Status</option>
              <option value="draft">Draft</option>
              <option value="planned">Planned</option>
              <option value="scheduled">Scheduled</option>
              <option value="published">Published</option>
            </select>
            <select
              aria-label="Filter by content type"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value as CalendarContentType | "all")}
              className="h-9 rounded-xl border border-[#E4DDF9] bg-white px-3 text-xs font-medium text-[#241B44]"
            >
              <option value="all">All Content</option>
              <option value="REEL">Reel</option>
              <option value="CAROUSEL">Carousel</option>
              <option value="POST">Post</option>
              <option value="STORY">Story</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <section className="rounded-2xl border border-[#EAE5FB] bg-white p-4 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-8">
            <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] font-semibold text-[#6B6488]">
              {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => (
                <div key={d} className="py-1.5">
                  {d}
                </div>
              ))}
            </div>

            <div className="mt-1 grid grid-cols-7 gap-1.5">
              {calendarDays.map((day) => {
                const iso = day.toISOString().slice(0, 10);
                const dayEntries = entriesByDate.get(iso) ?? [];
                const inMonth = day.getMonth() === cursorDate.getMonth();

                return (
                  <div
                    key={iso}
                    onClick={() => openCreateModal("planned", iso)}
                    className={cn(
                      "min-h-[82px] cursor-pointer rounded-xl border p-1.5 transition hover:border-[#C4B5FD]",
                      inMonth
                        ? "border-[#EFEBFB] bg-[#FCFBFF]"
                        : "border-[#F5F2FC] bg-[#FAF9FF]/60 opacity-60"
                    )}
                  >
                    <p className="text-[11px] font-semibold text-[#2C214D]">{day.getDate()}</p>
                    <div className="mt-1 space-y-1">
                      {dayEntries.slice(0, 2).map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            openEditModal(item);
                          }}
                          className={cn(
                            "block w-full truncate rounded border px-1.5 py-0.5 text-left text-[10px] font-semibold",
                            STATUS_BADGE_STYLES[item.status]
                          )}
                        >
                          {item.title}
                        </button>
                      ))}
                      {dayEntries.length > 2 ? (
                        <p className="text-[10px] font-semibold text-[#6D28D9]">
                          +{dayEntries.length - 2} more
                        </p>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          <div className="space-y-5 lg:col-span-4">
            <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
              <h2 className="font-sans text-base font-bold text-[#17112E]">
                Upcoming Content
              </h2>
              <p className="text-xs text-[#645B84]">
                Your next scheduled and planned items
              </p>

              <div className="mt-3.5 space-y-2.5">
                {upcomingEntries.length === 0 ? (
                  <p className="rounded-xl bg-[#FAF8FF] p-4 text-xs text-[#645B84]">
                    No upcoming planned or scheduled items yet. Click &ldquo;Create
                    Content&rdquo; or import AI ideas below.
                  </p>
                ) : (
                  upcomingEntries.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-2 rounded-xl border border-[#EFEBFB] bg-[#FCFBFF] p-3"
                    >
                      <button
                        type="button"
                        onClick={() => openEditModal(item)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <p className="truncate text-xs font-bold text-[#17112E]">
                          {item.title}
                        </p>
                        <p className="mt-0.5 text-[11px] text-[#645B84]">
                          {item.scheduled_date}
                          {item.scheduled_time ? ` · ${item.scheduled_time.slice(0, 5)}` : ""}
                        </p>
                      </button>
                      <span
                        className={cn(
                          "rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize",
                          STATUS_BADGE_STYLES[item.status]
                        )}
                      >
                        {item.status}
                      </span>
                      <button
                        type="button"
                        aria-label={`Delete ${item.title}`}
                        onClick={() => void handleDeleteEntry(item.id)}
                        className="rounded p-1 text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </section>

            <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
              <h2 className="font-sans text-base font-bold text-[#17112E]">Quick Actions</h2>
              <div className="mt-3 grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => openCreateModal("draft")}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-[#EFEBFB] bg-[#FAF8FF] p-3 text-xs font-semibold text-[#241B44] hover:border-[#C4B5FD]"
                >
                  <Plus className="h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
                  Create Draft
                </button>
                <button
                  type="button"
                  onClick={() => openCreateModal("scheduled")}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-[#EFEBFB] bg-[#FAF8FF] p-3 text-xs font-semibold text-[#241B44] hover:border-[#C4B5FD]"
                >
                  <CalendarIcon className="h-4 w-4 text-sky-600" aria-hidden="true" />
                  Schedule Post
                </button>
                <button
                  type="button"
                  onClick={() => openCreateModal("planned")}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-[#EFEBFB] bg-[#FAF8FF] p-3 text-xs font-semibold text-[#241B44] hover:border-[#C4B5FD]"
                >
                  <Sparkles className="h-4 w-4 text-fuchsia-600" aria-hidden="true" />
                  Plan Campaign
                </button>
                <button
                  type="button"
                  disabled={importingIdeas}
                  onClick={() => void handleImportIdeas()}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-[#EFEBFB] bg-[#FAF8FF] p-3 text-xs font-semibold text-[#241B44] hover:border-[#C4B5FD] disabled:opacity-50"
                >
                  <Upload className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  {importingIdeas ? "Importing..." : "Import Ideas"}
                </button>
              </div>
            </section>
          </div>
        </div>
      </div>

      {modalOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Manage calendar content"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#120726]/55 p-4 backdrop-blur-xs"
        >
          <form
            onSubmit={(e) => void handleSaveEntry(e)}
            className="w-full max-w-md space-y-4 rounded-2xl border border-[#E5DDFB] bg-white p-6 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-sans text-base font-bold text-[#17112E]">
                {editingEntry ? "Edit Calendar Entry" : "New Calendar Entry"}
              </h2>
              <button
                type="button"
                aria-label="Close modal"
                onClick={() => setModalOpen(false)}
                className="rounded-lg p-1 text-[#6C638B] hover:bg-[#FAF8FF]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <div>
              <label htmlFor="cal-title" className="block text-xs font-semibold text-[#2A1F4D]">
                Content Title
              </label>
              <input
                id="cal-title"
                required
                value={formTitle}
                onChange={(e) => setFormTitle(e.target.value)}
                placeholder="e.g. 5 AI Tools for Students"
                className="mt-1 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="cal-type" className="block text-xs font-semibold text-[#2A1F4D]">
                  Content Type
                </label>
                <select
                  id="cal-type"
                  value={formType}
                  onChange={(e) => setFormType(e.target.value as CalendarContentType)}
                  className="mt-1 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium"
                >
                  <option value="REEL">Reel</option>
                  <option value="CAROUSEL">Carousel</option>
                  <option value="POST">Post</option>
                  <option value="STORY">Story</option>
                </select>
              </div>
              <div>
                <label htmlFor="cal-status" className="block text-xs font-semibold text-[#2A1F4D]">
                  Status
                </label>
                <select
                  id="cal-status"
                  value={formStatus}
                  onChange={(e) => setFormStatus(e.target.value as CalendarStatus)}
                  className="mt-1 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium"
                >
                  <option value="draft">Draft</option>
                  <option value="planned">Planned</option>
                  <option value="scheduled">Scheduled</option>
                  <option value="published">Published</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="cal-date" className="block text-xs font-semibold text-[#2A1F4D]">
                  Scheduled Date
                </label>
                <input
                  id="cal-date"
                  type="date"
                  required
                  value={formDate}
                  onChange={(e) => setFormDate(e.target.value)}
                  className="mt-1 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs"
                />
              </div>
              <div>
                <label htmlFor="cal-time" className="block text-xs font-semibold text-[#2A1F4D]">
                  Scheduled Time
                </label>
                <input
                  id="cal-time"
                  type="time"
                  value={formTime}
                  onChange={(e) => setFormTime(e.target.value)}
                  className="mt-1 h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs"
                />
              </div>
            </div>

            <div>
              <label htmlFor="cal-notes" className="block text-xs font-semibold text-[#2A1F4D]">
                Caption / Notes
              </label>
              <textarea
                id="cal-notes"
                rows={3}
                value={formNotes}
                onChange={(e) => setFormNotes(e.target.value)}
                className="mt-1 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] p-3 text-xs"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" size="sm" onClick={() => setModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" disabled={saving}>
                {saving ? "Saving..." : "Save Entry"}
              </Button>
            </div>
          </form>
        </div>
      ) : null}
    </DashboardLayout>
  );
}
