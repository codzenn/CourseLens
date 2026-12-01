import { Skeleton } from "@/components/ui/skeleton"

/** Shared suspense fallback for course screens. */
export function CourseLoading() {
  return (
    <div className="mx-auto max-w-310 px-5 py-10 sm:px-8 xl:px-12">
      <Skeleton className="h-4 w-32" />
      <Skeleton className="mt-5 h-10 w-1/2" />
      <Skeleton className="mt-4 h-4 w-2/3" />
      <Skeleton className="mt-10 h-72 rounded-2xl" />
    </div>
  )
}
