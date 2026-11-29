import { Suspense } from "react";
import { CourseWorkspace } from "@/components/course-workspace";

async function CoursePageContent({
  params,
}: {
  params: Promise<{ courseId: string }>;
}) {
  const { courseId } = await params;
  return <CourseWorkspace courseId={courseId} />;
}

export default function CoursePage({
  params,
}: {
  params: Promise<{ courseId: string }>;
}) {
  return (
    <Suspense fallback={<div className="mx-auto max-w-310 animate-pulse px-5 py-10 sm:px-8"><div className="mb-6 h-4 w-32 rounded bg-[#e8ebf0]" /><div className="h-64 rounded-2xl bg-white" /></div>}>
      <CoursePageContent params={params} />
    </Suspense>
  );
}
