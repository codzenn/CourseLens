/**
 * Client-side conversation index. The backend exposes messages per conversation
 * but not a "list conversations" endpoint, so we remember the conversations a
 * student starts in this browser. No state-management framework required.
 */
export type ConversationSummary = {
  id: string
  title: string
  updatedAt: number
}

const MAX_REMEMBERED = 25

function storageKey(courseId: string): string {
  return `courselens:conversations:${courseId}`
}

export function listConversations(courseId: string): ConversationSummary[] {
  if (typeof window === "undefined") return []
  try {
    const raw = window.localStorage.getItem(storageKey(courseId))
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return (parsed as ConversationSummary[])
      .filter(
        (item) =>
          item &&
          typeof item.id === "string" &&
          typeof item.title === "string" &&
          typeof item.updatedAt === "number",
      )
      .sort((a, b) => b.updatedAt - a.updatedAt)
  } catch {
    return []
  }
}

export function rememberConversation(
  courseId: string,
  summary: { id: string; title: string },
): ConversationSummary[] {
  if (typeof window === "undefined") return []
  const next: ConversationSummary[] = [
    { id: summary.id, title: summary.title, updatedAt: Date.now() },
    ...listConversations(courseId).filter((item) => item.id !== summary.id),
  ].slice(0, MAX_REMEMBERED)
  try {
    window.localStorage.setItem(storageKey(courseId), JSON.stringify(next))
  } catch {
    // Storage may be unavailable (private mode); history is a convenience only.
  }
  return next
}

export function removeConversation(courseId: string, id: string): ConversationSummary[] {
  const next = listConversations(courseId).filter((item) => item.id !== id)
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(storageKey(courseId), JSON.stringify(next))
    } catch {
      // Ignore storage failures.
    }
  }
  return next
}
