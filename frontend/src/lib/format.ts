export function formatTimestamp(milliseconds: number): string {
  if (!Number.isFinite(milliseconds) || milliseconds < 0) {
    throw new RangeError("Timestamp must be a non-negative number of milliseconds.");
  }
  const totalSeconds = Math.floor(milliseconds / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return [hours, minutes, seconds]
    .map((value) => String(value).padStart(2, "0"))
    .join(":");
}

export function formatDuration(milliseconds: number | null): string {
  return milliseconds === null ? "Duration pending" : formatTimestamp(milliseconds);
}

export function formatBytes(bytes: number): string {
  return bytes < 1_000_000
    ? `${Math.max(1, Math.round(bytes / 1000))} KB`
    : `${(bytes / 1_000_000).toFixed(1)} MB`;
}

export function validateSubtitleFiles(files: File[]): string | null {
  if (!files.length) return "Choose at least one subtitle file.";
  if (files.length > 10) return "Upload a maximum of 10 files at a time.";
  const totalBytes = files.reduce((total, file) => total + file.size, 0);
  if (totalBytes > 20_000_000) return "The selected files exceed the 20 MB batch limit.";

  for (const file of files) {
    if (!/\.(srt|vtt)$/i.test(file.name)) {
      return `${file.name} is not an SRT or VTT file.`;
    }
    if (file.size > 5_000_000) {
      return `${file.name} exceeds the 5 MB per-file limit.`;
    }
  }
  return null;
}

export function excerptFromText(text: string, maxLength = 220): string {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (cleaned.length <= maxLength) return cleaned;
  return `${cleaned.slice(0, maxLength).trimEnd()}…`;
}
