"use client"

import { useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { Loader2, Plus } from "lucide-react"
import { toast } from "sonner"

import { ApiError, courseApi } from "@/lib/api"
import type { Course } from "@/lib/types"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"

type CreateCourseDialogProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Invoked with the created course so a parent can refresh its list. */
  onCreated?: (course: Course) => void
}

export function CreateCourseDialog({ open, onOpenChange, onCreated }: CreateCourseDialogProps) {
  const router = useRouter()
  const [title, setTitle] = useState("")
  const [description, setDescription] = useState("")
  const [firstSection, setFirstSection] = useState("")
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const reset = () => {
    setTitle("")
    setDescription("")
    setFirstSection("")
    setError(null)
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmedTitle = title.trim()
    if (!trimmedTitle) {
      setError("Give your course a title.")
      return
    }

    setSubmitting(true)
    setError(null)
    try {
      const sectionTitle = firstSection.trim()
      const course = await courseApi.createCourse({
        title: trimmedTitle,
        description: description.trim() ? description.trim() : null,
        sections: sectionTitle ? [{ title: sectionTitle, position: 0 }] : [],
      })
      toast.success("Course created", { description: trimmedTitle })
      onCreated?.(course)
      reset()
      onOpenChange(false)
      router.push(`/courses/${course.id}`)
    } catch (caught) {
      const message =
        caught instanceof ApiError ? caught.message : "Could not create the course."
      setError(message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) reset()
        onOpenChange(next)
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>New course</DialogTitle>
          <DialogDescription>
            Create a space for a course, then add transcript lessons to it.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="course-title" className="text-xs font-medium text-muted-foreground">
              Course title
            </label>
            <Input
              id="course-title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="Introduction to Biology"
              maxLength={255}
              autoFocus
              required
              aria-invalid={Boolean(error) || undefined}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="course-description" className="text-xs font-medium text-muted-foreground">
              Description <span className="text-muted-foreground/60">(optional)</span>
            </label>
            <Textarea
              id="course-description"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="First-year biology lectures"
              rows={3}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="course-section" className="text-xs font-medium text-muted-foreground">
              First section <span className="text-muted-foreground/60">(optional)</span>
            </label>
            <Input
              id="course-section"
              value={firstSection}
              onChange={(event) => setFirstSection(event.target.value)}
              placeholder="Cell Structure"
              maxLength={255}
            />
            <p className="text-xs text-muted-foreground">
              You can add more sections in the course workspace.
            </p>
          </div>

          {error ? (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : null}

          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? <Loader2 className="animate-spin" /> : <Plus />}
              Create course
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
