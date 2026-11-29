"use client";

import Link from "next/link";
import {
  ArrowUpRight,
  BookOpen,
  Clock3,
  FileAudio2,
  GraduationCap,
  Search,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { courseApi } from "@/lib/api";
import type { Course } from "@/lib/types";
import { CreateCourseDialog } from "@/components/create-course-dialog";

async function fetchCourses(): Promise<Course[]> {
  const items = await courseApi.listCourses();
  return Promise.all(items.map((item) => courseApi.getCourse(item.id)));
}

function CourseSkeleton() {
  return (
    <div className="animate-pulse rounded-2xl border border-[#e8ebf0] bg-white p-5">
      <div className="mb-6 size-11 rounded-xl bg-[#edf0f5]" />
      <div className="mb-2 h-4 w-2/3 rounded bg-[#edf0f5]" />
      <div className="h-3 w-full rounded bg-[#f1f3f6]" />
      <div className="mt-7 h-3 w-1/3 rounded bg-[#f1f3f6]" />
    </div>
  );
}

export function CourseLibrary() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");

  const loadCourses = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setCourses(await fetchCourses());
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not load your courses.";
      setError(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetchCourses()
      .then((result) => {
        if (!cancelled) setCourses(result);
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        const message = cause instanceof Error ? cause.message : "Could not load your courses.";
        setError(message);
        toast.error(message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  const filteredCourses = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return courses;
    return courses.filter((course) =>
      `${course.title} ${course.description ?? ""}`.toLowerCase().includes(query),
    );
  }, [courses, search]);

  const lessonCount = courses.reduce(
    (total, course) => total + course.sections.reduce((sum, section) => sum + section.lessons.length, 0),
    0,
  );

  return (
    <div className="mx-auto max-w-310 px-5 pb-16 pt-8 sm:px-8 sm:pt-11 xl:px-12">
      <div className="mb-10 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <div className="mb-3 flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.14em] text-[#7d8a9b]">
            <span className="size-1.5 rounded-full bg-[#6684f4]" />
            Your learning workspace
          </div>
          <h1 className="text-[32px] font-bold tracking-[-0.055em] text-[#202b3a] sm:text-[38px]">
            Course library
          </h1>
          <p className="mt-2 max-w-xl text-[14px] leading-6 text-[#7c8797]">
            Keep your lessons organized and ask questions with answers grounded in your course material.
          </p>
        </div>
        <CreateCourseDialog />
      </div>

      <section aria-label="Course library overview" className="mb-8 grid gap-3 sm:grid-cols-3">
        <div className="flex items-center gap-4 rounded-2xl border border-[#e8ebf0] bg-white px-5 py-4">
          <span className="grid size-10 place-items-center rounded-xl bg-[#f0f3ff] text-[#536fe6]"><BookOpen size={18} /></span>
          <div><p className="text-[11px] font-medium text-[#8a95a4]">Courses</p><p className="mt-0.5 text-xl font-bold tracking-tight text-[#253143]">{loading ? "—" : courses.length}</p></div>
        </div>
        <div className="flex items-center gap-4 rounded-2xl border border-[#e8ebf0] bg-white px-5 py-4">
          <span className="grid size-10 place-items-center rounded-xl bg-[#eef8f3] text-[#41a678]"><FileAudio2 size={18} /></span>
          <div><p className="text-[11px] font-medium text-[#8a95a4]">Lessons indexed</p><p className="mt-0.5 text-xl font-bold tracking-tight text-[#253143]">{loading ? "—" : lessonCount}</p></div>
        </div>
        <div className="flex items-center gap-4 rounded-2xl border border-[#e8ebf0] bg-white px-5 py-4">
          <span className="grid size-10 place-items-center rounded-xl bg-[#fff5e8] text-[#d89b3e]"><Sparkles size={18} /></span>
          <div><p className="text-[11px] font-medium text-[#8a95a4]">Grounded answers</p><p className="mt-0.5 text-xl font-bold tracking-tight text-[#253143]">Ready to explore</p></div>
        </div>
      </section>

      <div className="mb-5 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-[17px] font-bold tracking-[-0.03em] text-[#273345]">Your courses</h2>
          <p className="mt-1 text-[12px] text-[#8a95a4]">Open a course to upload lessons or start a conversation.</p>
        </div>
        <label className="relative block w-full sm:max-w-67.5">
          <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#a1aab7]" />
          <input
            aria-label="Search courses"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search courses"
            className="h-10 w-full rounded-xl border border-[#e6e9ef] bg-white pl-10 pr-3 text-[12px] text-[#344054] placeholder:text-[#a0a9b6] focus:border-[#9aaafa] focus:outline-none"
          />
        </label>
      </div>

      {error && (
        <div role="alert" className="mb-5 flex flex-col items-start justify-between gap-3 rounded-2xl border border-[#f1d8d4] bg-[#fff9f8] p-4 sm:flex-row sm:items-center">
          <p className="text-sm text-[#9d4c42]">{error}</p>
          <button onClick={() => void loadCourses()} className="text-xs font-bold text-[#a24e43] underline underline-offset-4">Try again</button>
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }, (_, index) => <CourseSkeleton key={index} />)}
        </div>
      ) : filteredCourses.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filteredCourses.map((course, index) => {
            const lessons = course.sections.reduce((sum, section) => sum + section.lessons.length, 0);
            return (
              <Link
                key={course.id}
                href={`/courses/${course.id}`}
                className="group relative overflow-hidden rounded-2xl border border-[#e8ebf0] bg-white p-5 transition duration-200 hover:-translate-y-0.5 hover:border-[#d7dffb] hover:shadow-[0_12px_30px_rgba(39,53,79,0.07)] focus-visible:outline"
              >
                <div className={`mb-5 grid size-11.5 place-items-center rounded-[15px] ${
                  index % 3 === 0 ? "bg-[#edf1ff] text-[#536fe6]" : index % 3 === 1 ? "bg-[#fff4e7] text-[#c8872a]" : "bg-[#eaf7f1] text-[#37a172]"
                }`}>
                  <GraduationCap size={22} />
                </div>
                <h3 className="max-w-[85%] truncate text-[15px] font-bold tracking-tight text-[#263244]">{course.title}</h3>
                <p className="mt-2 line-clamp-2 min-h-10 text-[12px] leading-5 text-[#8893a2]">
                  {course.description || "A focused space for your course lessons and questions."}
                </p>
                <div className="mt-5 flex items-center gap-4 border-t border-[#f0f1f4] pt-4 text-[11px] font-medium text-[#8792a1]">
                  <span className="inline-flex items-center gap-1.5"><BookOpen size={13} />{course.sections.length} sections</span>
                  <span className="inline-flex items-center gap-1.5"><Clock3 size={13} />{lessons} lessons</span>
                  <ArrowUpRight size={15} className="ml-auto text-[#aab2bf] transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-[#4667e8]" />
                </div>
              </Link>
            );
          })}
        </div>
      ) : (
        <div className="rounded-3xl border border-dashed border-[#dfe4eb] bg-white px-6 py-14 text-center sm:py-16">
          <div className="mx-auto mb-4 grid size-14 place-items-center rounded-[18px] bg-[#f1f4ff] text-[#536fe6]">
            {search ? <Search size={23} /> : <BookOpen size={24} />}
          </div>
          <h3 className="text-[16px] font-bold tracking-[-0.03em] text-[#273345]">
            {search ? "No courses match that search" : "Your course library is ready"}
          </h3>
          <p className="mx-auto mt-2 max-w-sm text-[13px] leading-6 text-[#8993a2]">
            {search
              ? "Try a different title or description."
              : "Create a course, add sections, and upload lesson transcripts to get started."}
          </p>
          {!search && <div className="mt-6"><CreateCourseDialog /></div>}
        </div>
      )}
    </div>
  );
}
