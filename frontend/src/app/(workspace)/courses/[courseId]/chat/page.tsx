import { Suspense } from "react"

import { CourseLoading } from "@/components/course-state"
import { CourseChat } from "@/components/course-chat"

async function CourseChatPageContent({ params }: { params: Promise<{ courseId: string }> }) {
  const { courseId } = await params
  return <CourseChat courseId={courseId} />
}

export default function CourseChatPage({ params }: { params: Promise<{ courseId: string }> }) {
  return (
    <Suspense fallback={<CourseLoading />}>
      <CourseChatPageContent params={params} />
    </Suspense>
  )
}
