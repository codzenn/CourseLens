import { Suspense } from "react";
import { CourseChat } from "@/components/course-chat";

async function CourseChatPageContent({
  params,
}: {
  params: Promise<{ courseId: string }>;
}) {
  const { courseId } = await params;
  return <CourseChat courseId={courseId} />;
}

export default function CourseChatPage({
  params,
}: {
  params: Promise<{ courseId: string }>;
}) {
  return (
    <Suspense fallback={<div className="mx-auto max-w-310 animate-pulse px-5 py-10 sm:px-8"><div className="mb-5 h-4 w-32 rounded bg-[#e8ebf0]" /><div className="h-[68vh] rounded-2xl bg-white" /></div>}>
      <CourseChatPageContent params={params} />
    </Suspense>
  );
}
