const TWO_DIGITS = { minimumIntegerDigits: 2, useGrouping: false } as const;

/** Render a millisecond offset as HH:MM:SS. */
export function formatTimestamp(milliseconds: number): string {
  const safe = Number.isFinite(milliseconds) && milliseconds > 0 ? milliseconds : 0;
  const totalSeconds = Math.floor(safe / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return `${hours.toLocaleString("en-US", TWO_DIGITS)}:${minutes.toLocaleString("en-US", TWO_DIGITS)}:${seconds.toLocaleString("en-US", TWO_DIGITS)}`;
}

/** Render a start/end millisecond range as HH:MM:SS – HH:MM:SS. */
export function formatTimestampRange(startMs: number, endMs: number): string {
  return `${formatTimestamp(startMs)} – ${formatTimestamp(endMs)}`;
}

/** Convert a millisecond offset to whole seconds for deep links. */
export function toSeconds(milliseconds: number): number {
  return Math.max(0, Math.floor(milliseconds / 1000));
}

/** Human-friendly duration such as "12m 04s" or "1h 03m". */
export function formatDuration(milliseconds: number | null): string | null {
  if (milliseconds === null || !Number.isFinite(milliseconds) || milliseconds <= 0) {
    return null;
  }
  const totalSeconds = Math.floor(milliseconds / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours > 0) {
    return `${hours}h ${minutes.toString().padStart(2, "0")}m`;
  }
  if (minutes > 0) {
    return `${minutes}m ${seconds.toString().padStart(2, "0")}s`;
  }
  return `${seconds}s`;
}

/**
 * Resolve a shareable video deep link for a citation when the source metadata
 * exposes a valid http(s) video URL. Never invents a URL.
 */
export function resolveVideoLink(
  chunkMetadata: Record<string, unknown>,
  startMs: number,
): string | null {
  const candidateKeys = ["video_url", "videoUrl", "source_url", "url"];
  for (const key of candidateKeys) {
    const value = chunkMetadata[key];
    if (typeof value !== "string" || value.length === 0) continue;
    try {
      const url = new URL(value);
      if (url.protocol !== "http:" && url.protocol !== "https:") continue;
      url.hash = `t=${toSeconds(startMs)}`;
      return url.toString();
    } catch {
      continue;
    }
  }
  return null;
}
