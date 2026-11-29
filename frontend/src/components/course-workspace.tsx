"use client";

import * as Dialog from "@radix-ui/react-dialog";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowUpRight,
  Check,
  ChevronDown,
  CircleAlert,
  FileAudio2,
  FileText,
  FolderPlus,
  LoaderCircle,
  MessageCircle,
  Plus,
  RefreshCw,
  UploadCloud,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { courseApi } from "@/lib/api";
import { formatBytes, formatDuration, validateSubtitleFiles } from "@/lib/format";
import type { Course, IngestionJob } from "@/lib/types";

type UploadEntry = {
  id: string;
  file: File;
  title: string;
  sectionId: string;
};

function ingestionJobsKey(courseId: string) {
  return `courselens:ingestion-jobs:${courseId}`;
}

function AddSectionDialog({
  courseId,
  position,
  onCreated,
}: {
  courseId: string;
  position: number;
  onCreated: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanTitle = title.trim();
    if (!cleanTitle) return;
    setSaving(true);
    try {
      await courseApi.createSection(courseId, { title: cleanTitle, position });
      setTitle("");
      setOpen(false);
      onCreated();
      toast.success("Section added.");
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Could not add the section.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <button className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#e5e9f0] bg-white px-3 text-[11px] font-bold text-[#657286] transition hover:border-[#cbd4f5] hover:text-[#4667e8]">
          <Plus size={14} /> Add section
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-[#172033]/40 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-32px)] max-w-105 -translate-x-1/2 -translate-y-1/2 rounded-[22px] border border-[#e9edf3] bg-white p-6 shadow-[0_24px_70px_rgba(26,39,62,0.22)]">
          <div className="mb-5 flex items-start justify-between">
            <div>
              <Dialog.Title className="text-lg font-bold tracking-[-0.04em] text-[#202b3a]">Add a section</Dialog.Title>
              <Dialog.Description className="mt-1 text-[12px] text-[#8490a0]">Group related lessons together.</Dialog.Description>
            </div>
            <Dialog.Close asChild><button aria-label="Close dialog" className="grid size-8 place-items-center rounded-lg text-[#8993a1] hover:bg-[#f4f6f9]"><X size={17} /></button></Dialog.Close>
          </div>
          <form onSubmit={submit} className="space-y-4">
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-[#485567]">Section name</span>
              <input autoFocus required maxLength={255} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Module 1 — The basics" className="h-11 w-full rounded-xl border border-[#e4e8ee] px-3.5 text-sm focus:border-[#8398f5] focus:outline-none" />
            </label>
            <div className="flex justify-end gap-2">
              <Dialog.Close asChild><button type="button" className="h-9 rounded-lg px-3 text-xs font-semibold text-[#697688] hover:bg-[#f4f6f9]">Cancel</button></Dialog.Close>
              <button disabled={saving} className="inline-flex h-9 items-center gap-2 rounded-lg bg-[#4667e8] px-3 text-xs font-bold text-white disabled:opacity-70">
                {saving && <LoaderCircle size={14} className="animate-spin" />}Create section
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function StatusBadge({ job }: { job: IngestionJob }) {
  const succeeded = job.status === "succeeded";
  const failed = job.status === "failed";
  const label = succeeded ? "Indexed" : failed ? "Needs attention" : job.status === "processing" ? "Indexing" : "Queued";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold ${
      succeeded ? "bg-[#eaf7f1] text-[#378d68]" : failed ? "bg-[#fff0ee] text-[#bd584b]" : "bg-[#eef2ff] text-[#526dd9]"
    }`}>
      {succeeded ? <Check size={12} /> : failed ? <CircleAlert size={12} /> : <LoaderCircle size={12} className="animate-spin" />}
      {label}
    </span>
  );
}

export function CourseWorkspace({ courseId }: { courseId: string }) {
  const [course, setCourse] = useState<Course | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [entries, setEntries] = useState<UploadEntry[]>([]);
  const [jobs, setJobs] = useState<IngestionJob[]>([]);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [sectionTitle, setSectionTitle] = useState("");
  const [creatingSection, setCreatingSection] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const jobsRef = useRef<IngestionJob[]>([]);
  const loadCourse = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      setCourse(await courseApi.getCourse(courseId));
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not load this course.";
      setLoadError(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
  }, [courseId]);

  useEffect(() => {
    let cancelled = false;
    courseApi.getCourse(courseId)
      .then((result) => {
        if (!cancelled) setCourse(result);
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        const message = cause instanceof Error ? cause.message : "Could not load this course.";
        setLoadError(message);
        toast.error(message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [courseId]);

  useEffect(() => {
    jobsRef.current = jobs;
  }, [jobs]);

  useEffect(() => {
    let cancelled = false;
    try {
      const saved = window.localStorage.getItem(ingestionJobsKey(courseId));
      if (!saved) return () => { cancelled = true; };
      const ids: unknown = JSON.parse(saved);
      if (!Array.isArray(ids) || !ids.every((id) => typeof id === "string")) {
        throw new Error("Saved ingestion progress is invalid.");
      }
      Promise.all(ids.map(async (id: string) => {
        try {
          return await courseApi.getIngestionJob(courseId, id);
        } catch {
          return null;
        }
      })).then(async (results) => {
        if (cancelled) return;
        const restored = results.filter((job): job is IngestionJob => job !== null);
        if (restored.length !== ids.length) {
          toast.error("Some saved ingestion jobs are no longer available.");
        }
        setJobs(restored);
        if (restored.some((job) => job.status === "succeeded")) {
          setCourse(await courseApi.getCourse(courseId));
        }
      }).catch((cause: unknown) => {
        if (!cancelled) {
          toast.error(cause instanceof Error ? cause.message : "Could not restore ingestion progress.");
        }
      });
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Could not read saved ingestion progress.");
    }
    return () => { cancelled = true; };
  }, [courseId]);

  useEffect(() => {
    const timer = window.setInterval(async () => {
      const active = jobsRef.current.filter((job) => job.status === "queued" || job.status === "processing");
      if (!active.length) return;
      try {
        const refreshed = await Promise.all(
          active.map((job) => courseApi.getIngestionJob(courseId, job.id)),
        );
        const justSucceeded = refreshed.some((next) => {
          const previous = active.find((job) => job.id === next.id);
          return next.status === "succeeded" && previous?.status !== "succeeded";
        });
        setJobs((current) => current.map((job) => refreshed.find((next) => next.id === job.id) ?? job));
        if (justSucceeded) setCourse(await courseApi.getCourse(courseId));
      } catch (cause) {
        toast.error(cause instanceof Error ? cause.message : "Could not refresh ingestion progress.");
      }
    }, 2500);
    return () => window.clearInterval(timer);
  }, [courseId]);

  const sections = course?.sections ?? [];
  const lessonCount = sections.reduce((sum, section) => sum + section.lessons.length, 0);

  function addFiles(files: File[]) {
    setFileError(null);
    const combined = [...entries.map((entry) => entry.file), ...files];
    const validation = validateSubtitleFiles(combined);
    if (validation) {
      setFileError(validation);
      return;
    }
    const defaultSection = sections[0]?.id ?? "";
    setEntries((current) => [
      ...current,
      ...files.map((file, index) => ({
        id: `${file.name}-${file.size}-${Date.now()}-${index}`,
        file,
        title: file.name.replace(/\.(srt|vtt)$/i, ""),
        sectionId: defaultSection,
      })),
    ]);
  }

  async function addSectionInline() {
    const title = sectionTitle.trim();
    if (!title) return;
    setCreatingSection(true);
    try {
      const section = await courseApi.createSection(courseId, {
        title,
        position: sections.length,
      });
      setCourse((current) => current
        ? { ...current, sections: [...current.sections, section].sort((a, b) => a.position - b.position) }
        : current);
      setEntries((current) => current.map((entry) => entry.sectionId ? entry : { ...entry, sectionId: section.id }));
      setSectionTitle("");
      toast.success("Section added.");
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Could not add the section.");
    } finally {
      setCreatingSection(false);
    }
  }

  async function startUpload() {
    if (!course || !entries.length) return;
    if (!sections.length || entries.some((entry) => !entry.sectionId)) {
      setFileError("Choose a section for every lesson before uploading.");
      return;
    }
    const validation = validateSubtitleFiles(entries.map((entry) => entry.file));
    if (validation) {
      setFileError(validation);
      return;
    }
    const positions = new Map<string, number>();
    for (const section of sections) {
      positions.set(section.id, section.lessons.length);
    }
    const manifest = new FormData();
    manifest.append(
      "manifest",
      JSON.stringify({
        lessons: entries.map((entry) => {
          const position = positions.get(entry.sectionId) ?? 0;
          positions.set(entry.sectionId, position + 1);
          return { section_id: entry.sectionId, title: entry.title.trim(), position };
        }),
      }),
    );

    setUploading(true);
    setFileError(null);
    try {
      const batch = await courseApi.uploadLessons(
        courseId,
        entries.map((entry) => entry.file),
        manifest,
      );
      const nextJobs = [
        ...batch.jobs.filter((job) => !jobs.some((existing) => existing.id === job.id)),
        ...jobs,
      ].slice(0, 25);
      setJobs(nextJobs);
      try {
        window.localStorage.setItem(
          ingestionJobsKey(courseId),
          JSON.stringify(nextJobs.map((job) => job.id)),
        );
      } catch {
        toast.error("Upload started, but this browser could not save its progress shortcut.");
      }
      setEntries([]);
      toast.success(
        batch.reused
          ? `Upload accepted. ${batch.reused} existing lesson${batch.reused === 1 ? " was" : "s were"} reused.`
          : "Upload accepted. Lesson indexing has started.",
      );
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not upload the selected files.";
      setFileError(message);
      toast.error(message);
    } finally {
      setUploading(false);
    }
  }

  async function retryJob(jobId: string) {
    try {
      const job = await courseApi.retryIngestionJob(courseId, jobId);
      setJobs((current) => current.map((existing) => existing.id === job.id ? job : existing));
      toast.success("Lesson retry started.");
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Could not retry this lesson.");
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-310 animate-pulse px-5 py-10 sm:px-8">
        <div className="mb-6 h-4 w-32 rounded bg-[#e8ebf0]" />
        <div className="mb-3 h-9 w-1/2 rounded bg-[#e8ebf0]" />
        <div className="h-4 w-2/3 rounded bg-[#edf0f4]" />
        <div className="mt-10 h-64 rounded-2xl bg-white" />
      </div>
    );
  }

  if (loadError || !course) {
    return (
      <div className="mx-auto max-w-175 px-5 py-20 text-center">
        <CircleAlert size={28} className="mx-auto text-[#c66a5e]" />
        <h1 className="mt-4 text-xl font-bold text-[#263244]">Course unavailable</h1>
        <p role="alert" className="mt-2 text-sm text-[#8490a0]">{loadError ?? "This course could not be found."}</p>
        <div className="mt-5 flex justify-center gap-3">
          <button onClick={() => void loadCourse()} className="rounded-xl bg-[#4667e8] px-4 py-2.5 text-xs font-bold text-white">Try again</button>
          <Link href="/" className="rounded-xl border border-[#e5e9f0] px-4 py-2.5 text-xs font-bold text-[#657286]">Back to library</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-310 px-5 pb-16 pt-7 sm:px-8 sm:pt-9 xl:px-12">
      <Link href="/" className="mb-6 inline-flex items-center gap-2 text-[12px] font-semibold text-[#8490a0] transition hover:text-[#4667e8]">
        <ArrowLeft size={15} /> Course library
      </Link>

      <section className="mb-7 overflow-hidden rounded-3xl border border-[#e8ebf0] bg-white">
        <div className="relative px-5 py-6 sm:px-8 sm:py-7">
          <div aria-hidden className="absolute -right-4 -top-20 size-56 rounded-full bg-[#f0f3ff] opacity-70 blur-2xl" />
          <div className="relative flex flex-col justify-between gap-5 md:flex-row md:items-end">
            <div className="max-w-2xl">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-[#f0f3ff] px-2.5 py-1 text-[10px] font-bold uppercase tracking-widest text-[#526dd9]">
                <span className="size-1.5 rounded-full bg-[#6684f4]" /> Course workspace
              </div>
              <h1 className="wrap-break-word text-[27px] font-bold tracking-tighter text-[#202b3a] sm:text-[34px]">{course.title}</h1>
              <p className="mt-2 max-w-xl text-[13px] leading-6 text-[#8490a0]">
                {course.description || "Organize your lessons and explore course concepts with grounded answers."}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="rounded-xl border border-[#e8ebf0] bg-white px-3.5 py-2.5">
                <p className="text-[10px] text-[#98a2af]">Sections</p>
                <p className="mt-0.5 text-sm font-bold text-[#2b3748]">{sections.length}</p>
              </div>
              <div className="rounded-xl border border-[#e8ebf0] bg-white px-3.5 py-2.5">
                <p className="text-[10px] text-[#98a2af]">Lessons</p>
                <p className="mt-0.5 text-sm font-bold text-[#2b3748]">{lessonCount}</p>
              </div>
              <Link href={`/courses/${courseId}/chat`} className="inline-flex h-11.5 items-center gap-2 rounded-xl bg-[#4667e8] px-4 text-[12px] font-bold text-white transition hover:bg-[#3352cc]">
                <MessageCircle size={16} /> Ask a question <ArrowUpRight size={14} />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.3fr)_minmax(320px,0.7fr)]">
        <section className="rounded-[22px] border border-[#e8ebf0] bg-white p-5 sm:p-6">
          <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-[16px] font-bold tracking-[-0.035em] text-[#263244]">Lesson library</h2>
                <span className="rounded-full bg-[#f1f3f6] px-2 py-0.5 text-[10px] font-bold text-[#778394]">{lessonCount}</span>
              </div>
              <p className="mt-1 text-[11px] text-[#909aa8]">Add sections and upload subtitle transcripts.</p>
            </div>
            <AddSectionDialog courseId={courseId} position={sections.length} onCreated={() => void loadCourse()} />
          </div>

          {sections.length ? (
            <div className="space-y-3">
              {sections.map((section) => (
                <div key={section.id} className="overflow-hidden rounded-xl border border-[#edf0f4]">
                  <div className="flex items-center gap-2 bg-[#fbfcfd] px-3.5 py-3">
                    <span className="grid size-7 place-items-center rounded-lg bg-[#edf1ff] text-[#5b73da]"><FolderPlus size={14} /></span>
                    <h3 className="min-w-0 flex-1 truncate text-[12px] font-bold text-[#3a4657]">{section.title}</h3>
                    <span className="text-[10px] font-medium text-[#98a2af]">{section.lessons.length} lessons</span>
                    <ChevronDown size={14} className="text-[#aab2bd]" />
                  </div>
                  {section.lessons.length ? (
                    <div className="divide-y divide-[#f1f3f6]">
                      {section.lessons.map((lesson) => (
                        <div key={lesson.id} className="flex items-center gap-3 px-3.5 py-3">
                          <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-[#f5f6f8] text-[#7d8a9b]"><FileAudio2 size={15} /></span>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-[11px] font-semibold text-[#4c5869]">{lesson.title}</p>
                            <p className="mt-0.5 truncate text-[10px] text-[#a2aab5]">{lesson.original_filename} · {lesson.source_format.toUpperCase()}</p>
                          </div>
                          <span className="hidden text-[10px] text-[#929cab] sm:block">{formatDuration(lesson.duration_ms)}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="px-3.5 py-3 text-[11px] text-[#a0a9b6]">No lessons in this section yet.</p>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-[#dfe4eb] px-4 py-8 text-center">
              <FolderPlus size={22} className="mx-auto text-[#a3afbf]" />
              <p className="mt-2 text-xs font-semibold text-[#697688]">Start by adding a section</p>
              <p className="mt-1 text-[11px] text-[#9aa4b1]">Sections keep your lessons organized by module.</p>
            </div>
          )}
        </section>

        <div className="space-y-5">
          <section className="rounded-[22px] border border-[#e8ebf0] bg-white p-5 sm:p-6">
            <div className="mb-4 flex items-start gap-3">
              <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#edf1ff] text-[#536fe6]"><UploadCloud size={18} /></span>
              <div>
                <h2 className="text-[15px] font-bold tracking-[-0.03em] text-[#263244]">Upload lessons</h2>
                <p className="mt-1 text-[11px] leading-5 text-[#8b96a5]">Add SRT or VTT transcripts to make this course searchable.</p>
              </div>
            </div>

            {sections.length === 0 && (
              <div className="mb-4 rounded-xl bg-[#fff8ee] p-3 text-[11px] leading-5 text-[#9a6d2d]">
                Add a section before uploading lesson transcripts.
              </div>
            )}

            <div
              role="button"
              tabIndex={0}
              aria-label="Choose SRT or VTT subtitle files"
              onClick={() => inputRef.current?.click()}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  inputRef.current?.click();
                }
              }}
              onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                addFiles(Array.from(event.dataTransfer.files));
              }}
              className={`cursor-pointer rounded-2xl border border-dashed px-4 py-7 text-center transition ${
                dragging ? "border-[#8097f7] bg-[#f2f5ff]" : "border-[#dfe4eb] bg-[#fbfcfd] hover:border-[#aab9f7] hover:bg-[#fafbff]"
              } ${sections.length === 0 ? "pointer-events-none opacity-50" : ""}`}
            >
              <input
                ref={inputRef}
                type="file"
                accept=".srt,.vtt,text/vtt,application/x-subrip"
                multiple
                hidden
                onChange={(event) => {
                  addFiles(Array.from(event.target.files ?? []));
                  event.target.value = "";
                }}
              />
              <span className="mx-auto grid size-10 place-items-center rounded-xl bg-white text-[#6179e6] shadow-sm"><UploadCloud size={20} /></span>
              <p className="mt-3 text-[11px] font-bold text-[#4a5668]">Drop files here or <span className="text-[#4667e8]">browse</span></p>
              <p className="mt-1 text-[10px] text-[#9aa4b1]">SRT or VTT · up to 5 MB per file</p>
            </div>

            {fileError && <p role="alert" className="mt-3 rounded-lg bg-[#fff1ef] px-3 py-2 text-[11px] leading-5 text-[#b74a3d]">{fileError}</p>}

            {sections.length === 0 && (
              <div className="mt-3 flex gap-2">
                <input value={sectionTitle} maxLength={255} onChange={(event) => setSectionTitle(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); void addSectionInline(); } }} placeholder="New section name" aria-label="New section name" className="h-9 min-w-0 flex-1 rounded-lg border border-[#e5e9f0] px-3 text-[11px] focus:border-[#8398f5] focus:outline-none" />
                <button onClick={() => void addSectionInline()} disabled={creatingSection || !sectionTitle.trim()} className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#edf1ff] px-3 text-[11px] font-bold text-[#4a65d5] disabled:opacity-50">
                  {creatingSection ? <LoaderCircle size={13} className="animate-spin" /> : <Plus size={13} />}Create
                </button>
              </div>
            )}

            {entries.length > 0 && (
              <div className="mt-4 space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-[#8792a1]">Selected files · {entries.length}</p>
                  <button onClick={() => { setEntries([]); setFileError(null); }} className="text-[10px] font-semibold text-[#9ba4b1] hover:text-[#c05a4d]">Clear all</button>
                </div>
                {entries.map((entry) => (
                  <div key={entry.id} className="rounded-xl border border-[#edf0f4] bg-white p-3">
                    <div className="flex items-center gap-2">
                      <FileText size={14} className="shrink-0 text-[#7384ca]" />
                      <span className="min-w-0 flex-1 truncate text-[11px] font-semibold text-[#4c5869]">{entry.file.name}</span>
                      <span className="shrink-0 text-[10px] text-[#a1aab5]">{formatBytes(entry.file.size)}</span>
                      <button aria-label={`Remove ${entry.file.name}`} onClick={() => setEntries((current) => current.filter((item) => item.id !== entry.id))} className="grid size-6 shrink-0 place-items-center rounded-md text-[#a1aab5] hover:bg-[#fff1ef] hover:text-[#bc594e]"><X size={13} /></button>
                    </div>
                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      <input value={entry.title} maxLength={255} onChange={(event) => setEntries((current) => current.map((item) => item.id === entry.id ? { ...item, title: event.target.value } : item))} aria-label={`Lesson title for ${entry.file.name}`} className="h-8 min-w-0 rounded-lg border border-[#e8ebf0] px-2.5 text-[10px] text-[#4c5869] focus:border-[#9aaafa] focus:outline-none" />
                      <select value={entry.sectionId} onChange={(event) => setEntries((current) => current.map((item) => item.id === entry.id ? { ...item, sectionId: event.target.value } : item))} aria-label={`Section for ${entry.file.name}`} className="h-8 min-w-0 rounded-lg border border-[#e8ebf0] bg-white px-2.5 text-[10px] text-[#657286] focus:border-[#9aaafa] focus:outline-none">
                        <option value="" disabled>Select section</option>
                        {sections.map((section) => <option key={section.id} value={section.id}>{section.title}</option>)}
                      </select>
                    </div>
                  </div>
                ))}
                <button
                  onClick={() => void startUpload()}
                  disabled={uploading}
                  className="mt-2 inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl bg-[#4667e8] text-[12px] font-bold text-white transition hover:bg-[#3352cc] disabled:cursor-not-allowed disabled:opacity-70"
                >
                  {uploading ? <LoaderCircle size={15} className="animate-spin" /> : <UploadCloud size={15} />}
                  {uploading ? "Uploading…" : `Upload ${entries.length} ${entries.length === 1 ? "lesson" : "lessons"}`}
                </button>
              </div>
            )}
          </section>

          {jobs.length > 0 && (
            <section aria-live="polite" className="rounded-[22px] border border-[#e8ebf0] bg-white p-5 sm:p-6">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-[14px] font-bold tracking-[-0.03em] text-[#263244]">Indexing progress</h2>
                  <p className="mt-1 text-[10px] text-[#919ba9]">Lessons become searchable when indexing completes.</p>
                </div>
                <RefreshCw size={15} className="text-[#a2aab6]" />
              </div>
              <div className="space-y-3">
                {jobs.map((job) => {
                  const lesson = sections.flatMap((section) => section.lessons).find((item) => item.id === job.lesson_id);
                  return (
                    <div key={job.id} className="rounded-xl border border-[#edf0f4] p-3">
                      <div className="flex items-center justify-between gap-3">
                        <p className="min-w-0 truncate text-[11px] font-semibold text-[#4a5668]">{lesson?.title ?? "New lesson"}</p>
                        <StatusBadge job={job} />
                      </div>
                      {(job.status === "queued" || job.status === "processing") && (
                        <div className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-[#eef1f5]">
                          <div className="h-full rounded-full bg-[#6684f4] transition-all" style={{ width: `${job.progress_percent}%` }} />
                        </div>
                      )}
                      {job.status === "failed" && (
                        <div className="mt-2 flex items-start justify-between gap-2">
                          <p className="line-clamp-2 text-[10px] leading-4 text-[#a66a60]">{job.error_message || "Indexing did not complete."}</p>
                          <button onClick={() => void retryJob(job.id)} className="inline-flex shrink-0 items-center gap-1 text-[10px] font-bold text-[#536fe6] hover:underline">
                            <RefreshCw size={11} /> Retry
                          </button>
                        </div>
                      )}
                      {job.status === "processing" && <p className="mt-1.5 text-right text-[9px] text-[#9aa4b1]">{job.progress_percent}%</p>}
                    </div>
                  );
                })}
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
