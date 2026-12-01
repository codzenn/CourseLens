"use client"

import { useMemo, useRef, useState, type DragEvent } from "react"
import { FileText, Loader2, Trash2, UploadCloud } from "lucide-react"
import { toast } from "sonner"

import { ApiError, courseApi, uploadLessons, type ManifestLesson } from "@/lib/api"
import type { Course, IngestionJob, Section } from "@/lib/types"
import {
  ACCEPT_ATTRIBUTE,
  formatBytes,
  MAX_FILE_BYTES,
  defaultLessonTitle,
  validateFiles,
} from "@/lib/upload"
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

const NEW_SECTION = "__new__"

type SelectedFile = {
  file: File
  title: string
}

type UploadDialogProps = {
  course: Course
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Called with the queued jobs, and the section list if it changed. */
  onUploaded: (jobs: IngestionJob[], sections: Section[]) => void
}

export function UploadDialog({ course, open, onOpenChange, onUploaded }: UploadDialogProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [files, setFiles] = useState<SelectedFile[]>([])
  const [sectionChoice, setSectionChoice] = useState<string>(
    course.sections[0]?.id ?? NEW_SECTION,
  )
  const [newSectionTitle, setNewSectionTitle] = useState("")
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState<string | null>(null)

  const batchBytes = useMemo(
    () => files.reduce((total, item) => total + item.file.size, 0),
    [files],
  )

  const reset = () => {
    setFiles([])
    setSectionChoice(course.sections[0]?.id ?? NEW_SECTION)
    setNewSectionTitle("")
    setProgress(0)
    setError(null)
  }

  const addFiles = (incoming: FileList | File[]) => {
    const list = Array.from(incoming)
    if (!list.length) return
    const { accepted, errors } = validateFiles(list, files.length)
    if (errors.length) {
      setError(errors.join(" "))
    } else {
      setError(null)
    }
    if (accepted.length) {
      setFiles((current) => [
        ...current,
        ...accepted.map((file) => ({ file, title: defaultLessonTitle(file.name) })),
      ])
    }
  }

  const handleDrop = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    setDragging(false)
    if (event.dataTransfer?.files) addFiles(event.dataTransfer.files)
  }

  const removeFile = (index: number) => {
    setFiles((current) => current.filter((_, position) => position !== index))
  }

  const renameFile = (index: number, title: string) => {
    setFiles((current) =>
      current.map((item, position) => (position === index ? { ...item, title } : item)),
    )
  }

  const handleStart = async () => {
    if (!files.length) {
      setError("Add at least one SRT or VTT file.")
      return
    }
    const blankTitle = files.find((item) => !item.title.trim())
    if (blankTitle) {
      setError("Every lesson needs a title.")
      return
    }

    setUploading(true)
    setError(null)
    setProgress(0)

    try {
      let sections = course.sections
      let sectionId = sectionChoice

      if (sectionChoice === NEW_SECTION) {
        const trimmed = newSectionTitle.trim()
        if (!trimmed) {
          setError("Name the new section.")
          setUploading(false)
          return
        }
        const created = await courseApi.createSection(course.id, {
          title: trimmed,
          position: sections.length,
        })
        sections = [...sections, created]
        sectionId = created.id
      }

      const target: Section | undefined = sections.find((section) => section.id === sectionId)
      const basePosition = target?.lessons?.length ?? 0

      const manifest: ManifestLesson[] = files.map((item, index) => ({
        section_id: sectionId,
        title: item.title.trim(),
        position: basePosition + index,
      }))

      const batch = await uploadLessons(
        course.id,
        files.map((item) => item.file),
        manifest,
        setProgress,
      )

      toast.success(
        batch.jobs.length === 1 ? "Lesson queued" : `${batch.jobs.length} lessons queued`,
        { description: "Indexing started. Track progress in the workspace." },
      )
      onUploaded(batch.jobs, sections)
      reset()
      onOpenChange(false)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The upload could not be completed.")
    } finally {
      setUploading(false)
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next && !uploading) reset()
        if (!uploading) onOpenChange(next)
      }}
    >
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Upload transcripts</DialogTitle>
          <DialogDescription>
            Add SRT or VTT files, give each lesson a title, then start indexing.
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-col gap-4">
          <label
            onDragOver={(event) => {
              event.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
              dragging ? "border-primary bg-primary/5" : "border-border hover:border-primary/50"
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              multiple
              accept={ACCEPT_ATTRIBUTE}
              className="sr-only"
              onChange={(event) => {
                if (event.target.files) addFiles(event.target.files)
                event.target.value = ""
              }}
            />
            <span className="grid size-12 place-items-center rounded-full bg-primary/10 text-primary ring-1 ring-primary/20">
              <UploadCloud className="size-6" />
            </span>
            <span className="mt-4 font-medium">
              Drag &amp; drop subtitle files here
            </span>
            <span className="mt-1 text-sm text-muted-foreground">
              or click to browse · SRT or VTT · up to {formatBytes(MAX_FILE_BYTES)} each
            </span>
          </label>

          {files.length ? (
            <div className="max-h-64 overflow-y-auto rounded-2xl border border-border">
              <ul className="divide-y divide-border">
                {files.map((item, index) => (
                  <li key={`${item.file.name}-${index}`} className="flex items-center gap-3 p-3">
                    <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground">
                      <FileText className="size-4" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <Input
                        value={item.title}
                        onChange={(event) => renameFile(index, event.target.value)}
                        aria-label={`Lesson title for ${item.file.name}`}
                        className="h-8"
                      />
                      <p className="mt-1 truncate text-xs text-muted-foreground">
                        {item.file.name} · {formatBytes(item.file.size)}
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove ${item.file.name}`}
                      onClick={() => removeFile(index)}
                    >
                      <Trash2 />
                    </Button>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {files.length ? (
            <div className="flex flex-col gap-2">
              <label htmlFor="upload-section" className="text-xs font-medium text-muted-foreground">
                Add lessons to
              </label>
              <select
                id="upload-section"
                value={sectionChoice}
                onChange={(event) => setSectionChoice(event.target.value)}
                className="h-9 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-input/30"
              >
                {course.sections.map((section) => (
                  <option key={section.id} value={section.id}>
                    {section.title}
                  </option>
                ))}
                <option value={NEW_SECTION}>+ New section…</option>
              </select>
              {sectionChoice === NEW_SECTION ? (
                <Input
                  value={newSectionTitle}
                  onChange={(event) => setNewSectionTitle(event.target.value)}
                  placeholder="New section title"
                  maxLength={255}
                  aria-label="New section title"
                />
              ) : null}
            </div>
          ) : null}

          {uploading ? (
            <div className="flex flex-col gap-1.5">
              <div className="flex justify-between text-xs text-muted-foreground">
                <span>Uploading…</span>
                <span>{progress}%</span>
              </div>
              <div
                role="progressbar"
                aria-label="Upload progress"
                aria-valuenow={progress}
                aria-valuemin={0}
                aria-valuemax={100}
                className="h-2 overflow-hidden rounded-full bg-muted"
              >
                <div
                  className="h-full rounded-full bg-primary transition-[width]"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          ) : null}

          {error ? (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : null}
        </div>

        <DialogFooter className="sm:items-center sm:justify-between">
          <span className="text-xs text-muted-foreground">
            {files.length} file{files.length === 1 ? "" : "s"} · {formatBytes(batchBytes)}
          </span>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="ghost"
              onClick={() => onOpenChange(false)}
              disabled={uploading}
            >
              Cancel
            </Button>
            <Button type="button" onClick={() => void handleStart()} disabled={uploading || !files.length}>
              {uploading ? <Loader2 className="animate-spin" /> : <UploadCloud />}
              Start ingestion
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
