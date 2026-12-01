/**
 * Client-side upload rules. These mirror the backend limits so students get
 * fast feedback — the backend always remains the security authority.
 */
export const ACCEPTED_EXTENSIONS = [".srt", ".vtt"] as const
export const ACCEPT_ATTRIBUTE = ACCEPTED_EXTENSIONS.join(",")
export const MAX_FILE_BYTES = 5_000_000
export const MAX_BATCH_BYTES = 20_000_000
export const MAX_FILES = 10

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function extensionOf(filename: string): string {
  const dot = filename.lastIndexOf(".")
  return dot === -1 ? "" : filename.slice(dot).toLowerCase()
}

export function isAcceptedFile(filename: string): boolean {
  return (ACCEPTED_EXTENSIONS as readonly string[]).includes(extensionOf(filename))
}

/** Derive a readable lesson title from a subtitle filename. */
export function defaultLessonTitle(filename: string): string {
  const withoutPath = filename.split(/[\\/]/).pop() ?? filename
  const dot = withoutPath.lastIndexOf(".")
  const base = dot === -1 ? withoutPath : withoutPath.slice(0, dot)
  return base.replace(/[_-]+/g, " ").trim() || withoutPath
}

export type FileValidation = {
  accepted: File[]
  errors: string[]
}

/**
 * Validate a candidate set of files against extension, per-file size, count,
 * and combined size limits. Returns the files that pass and human-readable
 * errors for the ones that do not.
 */
export function validateFiles(files: File[], alreadySelected = 0): FileValidation {
  const accepted: File[] = []
  const errors: string[] = []
  let totalBytes = 0

  for (const file of files) {
    if (!isAcceptedFile(file.name)) {
      errors.push(`${file.name} is not an SRT or VTT file.`)
      continue
    }
    if (file.size > MAX_FILE_BYTES) {
      errors.push(`${file.name} is larger than ${formatBytes(MAX_FILE_BYTES)}.`)
      continue
    }
    totalBytes += file.size
    accepted.push(file)
  }

  if (alreadySelected + files.length > MAX_FILES) {
    errors.push(`You can upload up to ${MAX_FILES} files at a time.`)
    return { accepted: [], errors }
  }
  if (totalBytes > MAX_BATCH_BYTES) {
    errors.push(`The batch is larger than ${formatBytes(MAX_BATCH_BYTES)}.`)
    return { accepted: [], errors }
  }

  return { accepted, errors }
}
