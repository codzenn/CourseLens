"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import Link from "next/link"
import {
  ArrowRight,
  CheckCircle2,
  Clock3,
  Layers,
  Loader2,
  MessageSquareQuote,
  Plus,
  RotateCw,
  UploadCloud,
  Video,
  XCircle,
} from "lucide-react"
import { toast } from "sonner"

import { ApiError, courseApi } from "@/lib/api"
import type { Course, IngestionJob, Lesson, Section } from "@/lib/types"
import { formatDuration } from "@/lib/format"
import { ErrorState } from "@/components/states"
import { UploadDialog } from "@/components/upload-dialog"
import { Reveal } from "@/components/motion"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"

const TERMINAL: IngestionJob["status"][] = ["succeeded", "failed"]

function JobStatusBadge({ job }: { job: IngestionJob }) {
  if (job.status === "succeeded") {
    return (
      <Badge variant="secondary" className="text-primary">
        <CheckCircle2 /> Indexed
      </Badge>
    )
  }
  if (job.status === "failed") {
    return (
      <Badge variant="destructive">
        <XCircle /> Failed
      </Badge>
    )
  }
  return (
    <Badge variant="secondary">
      <Loader2 className="animate-spin" /> {job.status === "queued" ? "Queued" : "Indexing"}
    </Badge>
  )
}

export function IngestionPanel({
  jobs,
  lessonTitles,
  onRetry,
  retrying,
}: {
  jobs: IngestionJob[]
  lessonTitles: Record<string, string>
  onRetry: (job: IngestionJob) => void
  retrying: string | null
}) {
  if (!jobs.length) return null
  return (
    <section
      aria-label="Ingestion jobs"
      className="workspace-panel p-5 sm:p-6"
    >
      <div className="flex items-center gap-2">
        <span className="size-2 rounded-full bg-primary" />
        <h2 className="font-heading text-base font-bold tracking-tight">Transcript indexing</h2>
      </div>
      <ul className="mt-4 flex flex-col divide-y divide-border">
        {jobs.map((job) => (
          <li key={job.id} className="flex flex-wrap items-center gap-3 py-3">
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">
                {lessonTitles[job.lesson_id] ?? "Lesson"}
              </p>
              {job.status === "failed" && job.error_message ? (
                <p className="mt-1 text-xs text-destructive">{job.error_message}</p>
              ) : null}
              {!TERMINAL.includes(job.status) ? (
                <div className="mt-2 flex items-center gap-2">
                  <div
                    role="progressbar"
                    aria-label={`Indexing progress for ${lessonTitles[job.lesson_id] ?? "lesson"}`}
                    aria-valuenow={job.progress_percent}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
                  >
                    <div
                      className="h-full rounded-full bg-primary transition-[width]"
                      style={{ width: `${job.progress_percent}%` }}
                    />
                  </div>
                  <span className="w-9 shrink-0 text-right text-xs text-muted-foreground">
                    {job.progress_percent}%
                  </span>
                </div>
              ) : null}
            </div>
            <JobStatusBadge job={job} />
            {job.status === "failed" ? (
              <Button
                variant="outline"
                size="sm"
                disabled={retrying === job.id}
                onClick={() => onRetry(job)}
              >
                {retrying === job.id ? <Loader2 className="animate-spin" /> : <RotateCw />}
                Retry
              </Button>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  )
}

export function CourseWorkspace({ courseId }: { courseId: string }) {
  const [course, setCourse] = useState<Course | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [jobs, setJobs] = useState<IngestionJob[]>([])
  const [retrying, setRetrying] = useState<string | null>(null)
  const [newSection, setNewSection] = useState("")
  const [addingSection, setAddingSection] = useState(false)

  const load = useCallback(async () => {
    try {
      const loaded = await courseApi.getCourse(courseId)
      setCourse(loaded)
      setError(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not load this course.")
    } finally {
      setLoading(false)
    }
  }, [courseId])

  useEffect(() => {
    const run = async () => {
      await load()
    }
    void run()
  }, [load])

  const retry = () => {
    setLoading(true)
    void load()
  }

  const lessonTitles = useMemo(() => {
    const map: Record<string, string> = {}
    for (const section of course?.sections ?? []) {
      for (const lesson of section.lessons) map[lesson.id] = lesson.title
    }
    return map
  }, [course])

  const activeJobs = useMemo(
    () => jobs.filter((job) => !TERMINAL.includes(job.status)),
    [jobs],
  )
  const activeJobIds = activeJobs.map((job) => job.id).join(",")

  // Poll non-terminal jobs until they settle, then refresh the course tree.
  useEffect(() => {
    if (!activeJobIds) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined
    const jobIds = activeJobIds.split(",")
    const tick = async () => {
      const results = await Promise.allSettled(
        jobIds.map((jobId) => courseApi.getIngestionJob(courseId, jobId)),
      )
      if (cancelled) return

      const updates = new Map<string, IngestionJob>()
      let allDone = true
      results.forEach((result, index) => {
        if (result.status === "fulfilled") {
          const jobId = jobIds[index]
          if (jobId) updates.set(jobId, result.value)
          if (!TERMINAL.includes(result.value.status)) allDone = false
        } else {
          allDone = false
        }
      })
      setJobs((current) =>
        current.map((job) => updates.get(job.id) ?? job),
      )
      if (allDone) {
        try {
          setCourse(await courseApi.getCourse(courseId))
          toast.success("Indexing finished")
        } catch (caught) {
          toast.error(
            caught instanceof ApiError
              ? caught.message
              : "Indexing finished, but the course could not be refreshed.",
          )
        }
        return
      }

      timer = setTimeout(() => void tick(), 2000)
    }
    void tick()
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [activeJobIds, courseId])

  const handleUploaded = (created: IngestionJob[], sections: Section[]) => {
    setJobs((current) => [...created, ...current])
    setCourse((current) => (current ? { ...current, sections } : current))
  }

  const handleRetry = async (job: IngestionJob) => {
    setRetrying(job.id)
    try {
      const updated = await courseApi.retryIngestionJob(courseId, job.id)
      setJobs((current) => current.map((item) => (item.id === updated.id ? updated : item)))
      toast.success("Retrying lesson indexing")
    } catch (caught) {
      toast.error(caught instanceof ApiError ? caught.message : "Could not retry this lesson.")
    } finally {
      setRetrying(null)
    }
  }

  const handleAddSection = async () => {
    const title = newSection.trim()
    if (!title || !course) return
    setAddingSection(true)
    try {
      const created = await courseApi.createSection(course.id, {
        title,
        position: course.sections.length,
      })
      setCourse((current) =>
        current ? { ...current, sections: [...current.sections, created] } : current,
      )
      setNewSection("")
      toast.success("Section added")
    } catch (caught) {
      toast.error(caught instanceof ApiError ? caught.message : "Could not add the section.")
    } finally {
      setAddingSection(false)
    }
  }

  if (loading) {
    return (
      <div className="workspace-page">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="mt-4 h-10 w-1/2" />
        <Skeleton className="mt-4 h-4 w-2/3" />
        <Skeleton className="mt-8 h-64 rounded-2xl" />
      </div>
    )
  }

  if (error || !course) {
    return (
      <div className="workspace-page">
        <ErrorState message={error ?? "Course not found."} onRetry={retry} />
      </div>
    )
  }

  const totalLessons = course.sections.reduce(
    (total, section) => total + section.lessons.length,
    0,
  )

  return (
    <div className="workspace-page">
      <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
        <Link href="/library" className="transition-colors hover:text-foreground">
          Library
        </Link>
        <span aria-hidden="true">/</span>
        <span className="text-foreground">{course.title}</span>
      </nav>

      <header className="workspace-panel mt-5 grid gap-7 p-5 sm:p-7 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
        <div className="min-w-0">
          <p className="eyebrow">Course space</p>
          <h1 className="mt-3 max-w-4xl wrap-break-word font-display text-3xl font-semibold tracking-[-0.06em] sm:text-5xl">
            {course.title}
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground sm:text-base">
            {course.description ?? "Bring your lessons together and make room for better questions."}
          </p>
          <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2 border-t border-border pt-4">
            <span className="inline-flex items-center gap-2 text-xs font-medium text-muted-foreground">
              <Layers className="size-3.5 text-primary" />
              <strong className="text-foreground">{course.sections.length}</strong>
              section{course.sections.length === 1 ? "" : "s"}
            </span>
            <span className="inline-flex items-center gap-2 text-xs font-medium text-muted-foreground">
              <Video className="size-3.5 text-primary" />
              <strong className="text-foreground">{totalLessons}</strong>
              lesson{totalLessons === 1 ? "" : "s"}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 lg:justify-end">
          <Button variant="outline" size="lg" className="h-11 rounded-xl px-4" onClick={() => setUploadOpen(true)}>
            <UploadCloud />
            Upload transcripts
          </Button>
          <Button asChild size="lg" className="h-11 rounded-xl px-4">
            <Link href={`/courses/${course.id}/chat`}>
              <MessageSquareQuote />
              Ask CourseLens
            </Link>
          </Button>
        </div>
      </header>

      <div className="mt-6 flex flex-col gap-5">
        <IngestionPanel
          jobs={jobs}
          lessonTitles={lessonTitles}
          onRetry={(job) => void handleRetry(job)}
          retrying={retrying}
        />

        <section aria-label="Course contents" className="workspace-panel p-5 sm:p-7">
          <div className="flex flex-col gap-4 border-b border-border pb-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="eyebrow">Your material</p>
              <h2 className="mt-1.5 font-heading text-lg font-bold tracking-tight">Sections &amp; lessons</h2>
            </div>
            <form
              className="flex gap-2"
              onSubmit={(event) => {
                event.preventDefault()
                void handleAddSection()
              }}
            >
              <Input
                value={newSection}
                onChange={(event) => setNewSection(event.target.value)}
                placeholder="Add a section"
                maxLength={255}
                aria-label="New section title"
                className="h-10 w-full rounded-xl bg-background sm:w-56"
              />
              <Button type="submit" variant="outline" className="h-10 rounded-xl" disabled={addingSection || !newSection.trim()}>
                {addingSection ? <Loader2 className="animate-spin" /> : <Plus />}
                Add
              </Button>
            </form>
          </div>

          {course.sections.length === 0 ? (
            <div className="mt-6 rounded-2xl border border-dashed border-border bg-background/70 px-6 py-12 text-center">
              <span className="mx-auto grid size-11 place-items-center rounded-xl bg-accent text-primary">
                <Layers className="size-5" />
              </span>
              <p className="mt-4 font-heading text-sm font-bold">Start with a section</p>
              <p className="mx-auto mt-1.5 max-w-sm text-sm leading-6 text-muted-foreground">
                Organize the course into sections, then add transcript files to build your study space.
              </p>
            </div>
          ) : (
            <ul className="mt-5 flex flex-col gap-3">
              {course.sections.map((section, index) => (
                <Reveal as="li" key={section.id} delay={Math.min(index, 5) * 45}>
                  <div className="rounded-xl border border-border bg-background/55 p-4 sm:p-5">
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-3">
                        <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-accent text-primary">
                          <Layers className="size-4" />
                        </span>
                        <h3 className="truncate text-sm font-bold">{section.title}</h3>
                      </div>
                      <span className="shrink-0 rounded-full bg-muted px-2.5 py-1 text-[0.68rem] font-medium text-muted-foreground">
                        {section.lessons.length} lesson{section.lessons.length === 1 ? "" : "s"}
                      </span>
                    </div>
                    {section.lessons.length ? (
                      <ul className="mt-3 flex flex-col divide-y divide-border/80">
                        {section.lessons.map((lesson: Lesson) => (
                          <li key={lesson.id} className="flex items-center gap-3 py-3">
                            <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-card text-primary ring-1 ring-border/70">
                              <Video className="size-4" />
                            </span>
                            <span className="min-w-0 flex-1 truncate text-sm font-medium">{lesson.title}</span>
                            <span className="rounded-md bg-muted px-2 py-1 text-[0.62rem] font-semibold tracking-wide text-muted-foreground">
                              {lesson.source_format.toUpperCase()}
                            </span>
                            {formatDuration(lesson.duration_ms) ? (
                              <span className="inline-flex items-center gap-1 text-xs tabular-nums text-muted-foreground">
                                <Clock3 className="size-3" />
                                {formatDuration(lesson.duration_ms)}
                              </span>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-3 pl-11 text-sm text-muted-foreground">
                        No lessons in this section yet.
                      </p>
                    )}
                  </div>
                </Reveal>
              ))}
            </ul>
          )}

          <div className="mt-5 flex flex-wrap items-center gap-4 border-t border-border pt-5">
            <Button variant="outline" className="rounded-xl" onClick={() => setUploadOpen(true)}>
              <UploadCloud />
              Upload transcripts
            </Button>
            <Link
              href={`/courses/${course.id}/chat`}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
            >
              Ask questions about this course
              <ArrowRight className="size-4" />
            </Link>
          </div>
        </section>
      </div>

      <UploadDialog
        course={course}
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        onUploaded={handleUploaded}
      />
    </div>
  )
}
