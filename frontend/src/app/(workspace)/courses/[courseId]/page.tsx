import { Suspense } from "react"

import { CourseLoading } from "@/components/course-state"
import { CourseWorkspace } from "@/components/course-workspace"

async function CoursePageContent({ params }: { params: Promise<{ courseId: string }> }) {
  const { courseId } = await params
  return <CourseWorkspace courseId={courseId} />
}

export default function CoursePage({ params }: { params: Promise<{ courseId: string }> }) {
  return (
    <Suspense fallback={<CourseLoading />}>
      <CoursePageContent params={params} />
    </Suspense>
  )
}
