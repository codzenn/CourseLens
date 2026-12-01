"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import Link from "next/link"
import {
  ArrowUpRight,
  BookOpen,
  BookOpenCheck,
  FolderOpen,
  Layers,
  Library,
  Plus,
  Search,
  Video,
} from "lucide-react"

import { courseApi, ApiError } from "@/lib/api"
import type { CourseListItem } from "@/lib/types"
import { CreateCourseDialog } from "@/components/create-course-dialog"
import { Reveal } from "@/components/motion"
import { EmptyState, ErrorState } from "@/components/states"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"

type CourseSummary = CourseListItem & {
  sectionCount: number | null
  lessonCount: number | null
}

/** Turn the course list into summaries with section/lesson counts from details. */
async function loadSummaries(): Promise<CourseSummary[]> {
  const courses = await courseApi.listCourses()
  const details = await Promise.allSettled(courses.map((course) => courseApi.getCourse(course.id)))
  return courses.map((course, index) => {
    const detail = details[index]
    if (detail.status !== "fulfilled") {
      return { ...course, sectionCount: null, lessonCount: null }
    }
    const sections = detail.value.sections ?? []
    return {
      ...course,
      sectionCount: sections.length,
      lessonCount: sections.reduce((total, section) => total + (section.lessons?.length ?? 0), 0),
    }
  })
}

function CourseCardSkeleton() {
  return (
    <div className="rounded-2xl border border-border bg-card p-6">
      <Skeleton className="h-5 w-3/5" />
      <Skeleton className="mt-3 h-4 w-full" />
      <Skeleton className="mt-2 h-4 w-4/5" />
      <div className="mt-6 flex gap-2">
        <Skeleton className="h-6 w-20 rounded-full" />
        <Skeleton className="h-6 w-20 rounded-full" />
      </div>
    </div>
  )
}

export function CourseLibrary() {
  const [courses, setCourses] = useState<CourseSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState("")
  const [createOpen, setCreateOpen] = useState(false)

  const load = useCallback(async () => {
    try {
      const summaries = await loadSummaries()
      setCourses(summaries)
      setError(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not load your courses.")
    } finally {
      setLoading(false)
    }
  }, [])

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

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    if (!needle) return courses
    return courses.filter((course) => {
      const haystack = `${course.title} ${course.description ?? ""}`.toLowerCase()
      return haystack.includes(needle)
    })
  }, [courses, query])

  return (
    <div className="workspace-page">
      <header className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_20rem] xl:items-end">
        <div>
          <div className="eyebrow flex items-center gap-2">
            <span className="size-1.5 rounded-full bg-primary" />
            Your study space
          </div>
          <h1 className="mt-3 font-display text-4xl font-semibold tracking-[-0.06em] sm:text-5xl">
            Course library
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground sm:text-base">
            A home for the ideas you’re learning. Open a course to add transcripts or ask a
            question grounded in your lessons.
          </p>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row xl:flex-col">
          <div className="flex flex-1 items-center gap-3 rounded-2xl border border-border bg-card px-4 py-3.5">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-primary">
              <BookOpenCheck className="size-[1.15rem]" />
            </span>
            <div className="min-w-0">
              <p className="text-sm font-semibold">Start with what you’re studying</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Every course gets its own searchable space.
              </p>
            </div>
          </div>
          <Button
            size="lg"
            className="h-12 shrink-0 rounded-xl px-5 shadow-sm"
            onClick={() => setCreateOpen(true)}
          >
            <Plus />
            Create a course
          </Button>
        </div>
      </header>

      <section className="mt-10">
        <div className="mb-5 flex flex-col gap-4 border-b border-border pb-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <BookOpen className="size-4 text-primary" />
              <h2 className="font-heading text-base font-bold tracking-tight">Your courses</h2>
              {!loading ? (
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                  {courses.length}
                </span>
              ) : null}
            </div>
            <p className="mt-1.5 text-xs text-muted-foreground">
              Open a course to explore, organize, and ask.
            </p>
          </div>
          <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Find a course"
              aria-label="Search courses"
              className="h-10 rounded-xl border-border bg-card pl-10"
            />
          </div>
        </div>

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <CourseCardSkeleton key={index} />
            ))}
          </div>
        ) : error ? (
          <ErrorState message={error} onRetry={retry} />
        ) : courses.length === 0 ? (
          <EmptyState
            icon={<Library className="size-6" />}
            title="No courses yet"
            description="Create your first course to start turning lecture transcripts into cited answers."
            action={
              <Button onClick={() => setCreateOpen(true)}>
                <Plus />
                Create a course
              </Button>
            }
          />
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<Search className="size-6" />}
            title="No matches"
            description={`Nothing in your library matches “${query.trim()}”. Try a different search.`}
            action={
              <Button variant="outline" onClick={() => setQuery("")}>
                Clear search
              </Button>
            }
          />
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {filtered.map((course, index) => (
              <Reveal as="li" key={course.id} delay={Math.min(index, 5) * 55}>
                <Link
                  href={`/courses/${course.id}`}
                  className="course-card group focus-visible:outline-none"
                >
                  <div
                    className="course-cover"
                    data-tone={["sage", "blue", "sand", "rose"][index % 4]}
                    aria-hidden="true"
                  >
                    <span className="course-cover-label">Course space</span>
                    <span className="absolute right-4 bottom-3 z-1 grid size-11 place-items-center rounded-2xl border border-white/55 bg-white/30 text-[#385b4d] backdrop-blur-sm">
                      <FolderOpen className="size-5" />
                    </span>
                  </div>
                  <div className="flex flex-1 flex-col px-2 pt-4 pb-2">
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="font-heading text-[1.05rem] font-bold leading-snug tracking-tight">
                        {course.title}
                      </h3>
                      <ArrowUpRight className="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary" />
                    </div>
                    <p className="mt-2 line-clamp-2 min-h-10 text-sm leading-5 text-muted-foreground">
                      {course.description ?? "A new space for your course materials."}
                    </p>
                    <div className="mt-4 flex flex-wrap gap-2">
                      <Badge variant="secondary" className="rounded-lg px-2.5 py-1 text-[0.68rem]">
                        <Layers />
                        {course.sectionCount === null
                          ? "Sections"
                          : `${course.sectionCount} section${course.sectionCount === 1 ? "" : "s"}`}
                      </Badge>
                      <Badge variant="secondary" className="rounded-lg px-2.5 py-1 text-[0.68rem]">
                        <Video />
                        {course.lessonCount === null
                          ? "Lessons"
                          : `${course.lessonCount} lesson${course.lessonCount === 1 ? "" : "s"}`}
                      </Badge>
                    </div>
                  </div>
                </Link>
              </Reveal>
            ))}
          </ul>
        )}
      </section>

      <CreateCourseDialog open={createOpen} onOpenChange={setCreateOpen} onCreated={() => void load()} />
    </div>
  )
}
