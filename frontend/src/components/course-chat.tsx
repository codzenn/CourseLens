"use client"

import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import {
  AlertCircle,
  Bot,
  History,
  Loader2,
  MessageSquarePlus,
  Send,
  Sparkles,
  UserRound,
} from "lucide-react"
import { toast } from "sonner"

import { ApiError, courseApi, streamChat } from "@/lib/api"
import type { ChatMessage, Course, GroundedAnswer, Lesson } from "@/lib/types"
import { CitationList } from "@/components/source-citations"
import { EmptyState, ErrorState } from "@/components/states"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import {
  listConversations,
  rememberConversation,
  type ConversationSummary,
} from "@/lib/conversation-store"

type UiMessage = {
  id: string
  role: "user" | "assistant"
  content: string
  answer: GroundedAnswer | null
  pending?: boolean
  error?: string | null
}

const ALL_LESSONS = "__all__"

function followUps(answer: GroundedAnswer | null, course: Course): string[] {
  const suggestions = ["Summarize that in simpler terms."]
  const lesson = answer?.sources[0]?.lesson_title
  if (lesson) suggestions.push(`What else does “${lesson}” cover?`)
  else if (course.sections[0]?.lessons[0]) {
    suggestions.push(`What does “${course.sections[0].lessons[0].title}” cover?`)
  }
  suggestions.push("Which timestamps should I review first?")
  return suggestions.slice(0, 3)
}

export function CourseChat({ courseId }: { courseId: string }) {
  const router = useRouter()
  const searchParams = useSearchParams()
  const initialConversation = searchParams.get("c")

  const [course, setCourse] = useState<Course | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [messages, setMessages] = useState<UiMessage[]>([])
  const [conversationId, setConversationId] = useState<string | null>(initialConversation)
  const [history, setHistory] = useState<ConversationSummary[]>(() =>
    listConversations(courseId),
  )
  const [lessonFilter, setLessonFilter] = useState<string>(ALL_LESSONS)
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState<string | null>(null)
  const [lastQuery, setLastQuery] = useState<string | null>(null)
  const [loadingHistory, setLoadingHistory] = useState(Boolean(initialConversation))

  const endRef = useRef<HTMLDivElement | null>(null)

  const lessons = useMemo<Lesson[]>(
    () => (course?.sections ?? []).flatMap((section) => section.lessons),
    [course],
  )

  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        const loaded = await courseApi.getCourse(courseId)
        if (!cancelled) setCourse(loaded)
      } catch (caught) {
        if (!cancelled) {
          setLoadError(caught instanceof ApiError ? caught.message : "Could not load this course.")
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [courseId])

  // Restore a remembered conversation when the page is opened with ?c=…
  useEffect(() => {
    if (!initialConversation) return
    let cancelled = false
    const run = async () => {
      try {
        const stored = await courseApi.getMessages(initialConversation)
        if (cancelled) return
        setMessages(
          stored.map((message: ChatMessage) => ({
            id: message.id,
            role: message.role,
            content: message.role === "assistant" ? (message.answer?.answer ?? message.content) : message.content,
            answer: message.answer,
          })),
        )
      } catch {
        if (!cancelled) toast.error("Could not load that conversation.")
      } finally {
        if (!cancelled) setLoadingHistory(false)
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [initialConversation])

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" })
  }, [messages, status])

  const send = useCallback(
    async (rawQuery: string) => {
      const text = rawQuery.trim()
      if (!text || status) return
      const userMessage: UiMessage = {
        id: `user-${Date.now()}`,
        role: "user",
        content: text,
        answer: null,
      }
      const placeholderId = `assistant-${Date.now()}`
      const placeholder: UiMessage = {
        id: placeholderId,
        role: "assistant",
        content: "",
        answer: null,
        pending: true,
      }
      setMessages((current) => [...current, userMessage, placeholder])
      setQuery("")
      setLastQuery(text)
      setStatus("Thinking…")

      try {
        const response = await streamChat(
          courseId,
          {
            query: text,
            lesson_id: lessonFilter === ALL_LESSONS ? null : lessonFilter,
            conversation_id: conversationId,
          },
          setStatus,
        )
        setConversationId(response.conversation_id)
        setHistory(rememberConversation(courseId, { id: response.conversation_id, title: text }))
        setMessages((current) =>
          current.map((message) =>
            message.id === placeholderId
              ? {
                  ...message,
                  pending: false,
                  content: response.answer.answer,
                  answer: response.answer,
                }
              : message,
          ),
        )
        router.replace(`/courses/${courseId}/chat?c=${response.conversation_id}`, { scroll: false })
      } catch (caught) {
        const message =
          caught instanceof ApiError ? caught.message : "The answer could not be generated."
        setMessages((current) =>
          current.map((item) =>
            item.id === placeholderId
              ? { ...item, pending: false, error: message }
              : item,
          ),
        )
      } finally {
        setStatus(null)
      }
    },
    [courseId, conversationId, lessonFilter, router, status],
  )

  const startNewConversation = () => {
    setMessages([])
    setConversationId(null)
    setStatus(null)
    setLastQuery(null)
    router.replace(`/courses/${courseId}/chat`, { scroll: false })
  }

  const openConversation = (id: string) => {
    setConversationId(id)
    router.replace(`/courses/${courseId}/chat?c=${id}`, { scroll: false })
  }

  if (loading) {
    return (
      <div className="workspace-page chat-page">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="mt-4 h-9 w-1/3" />
        <Skeleton className="mt-8 h-24 rounded-2xl" />
        <Skeleton className="mt-4 h-40 rounded-2xl" />
      </div>
    )
  }

  if (loadError || !course) {
    return (
      <div className="workspace-page chat-page">
        <ErrorState message={loadError ?? "Course not found."} onRetry={() => router.refresh()} />
      </div>
    )
  }

  const conversationMenu = (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm" aria-label="Conversation history">
          <History />
          <span className="hidden sm:inline">History</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="max-h-80 w-64 overflow-y-auto">
        <DropdownMenuLabel>Conversations</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {history.length ? (
          history.map((item) => (
            <DropdownMenuItem
              key={item.id}
              onSelect={() => openConversation(item.id)}
              className="flex flex-col items-start gap-0.5"
            >
              <span className="line-clamp-1 text-sm">{item.title}</span>
              <span className="text-xs text-muted-foreground">
                {new Date(item.updatedAt).toLocaleString()}
              </span>
            </DropdownMenuItem>
          ))
        ) : (
          <p className="px-2 py-4 text-center text-sm text-muted-foreground">
            No saved conversations yet.
          </p>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )

  return (
    <div className="workspace-page chat-page">
      <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
        <Link href="/library" className="transition-colors hover:text-foreground">
          Library
        </Link>
        <span aria-hidden="true">/</span>
        <Link
          href={`/courses/${course.id}`}
          className="transition-colors hover:text-foreground"
        >
          {course.title}
        </Link>
        <span aria-hidden="true">/</span>
        <span className="text-foreground">Chat</span>
      </nav>

      <header className="workspace-panel mt-5 flex flex-col gap-5 p-5 sm:p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="eyebrow">Course assistant</p>
          <h1 className="mt-2 font-display text-2xl font-semibold tracking-tighter sm:text-3xl">
            {course.title}
          </h1>
          <p className="mt-1.5 text-sm text-muted-foreground">
            Ask across your transcripts. Every answer stays connected to its source.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="lesson-filter" className="sr-only">
            Filter by lesson
          </label>
          <select
            id="lesson-filter"
            value={lessonFilter}
            onChange={(event) => setLessonFilter(event.target.value)}
            className="h-10 max-w-60 rounded-xl border border-input bg-background px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <option value={ALL_LESSONS}>All lessons</option>
            {lessons.map((lesson) => (
              <option key={lesson.id} value={lesson.id}>
                {lesson.title}
              </option>
            ))}
          </select>
          {conversationMenu}
          <Button
            variant="outline"
            size="sm"
            aria-label="New conversation"
            onClick={startNewConversation}
          >
            <MessageSquarePlus />
            <span className="hidden sm:inline">New chat</span>
          </Button>
        </div>
      </header>

      <div className="mx-auto mt-7 flex w-full max-w-216 flex-col gap-6">
        {loadingHistory ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin" /> Loading conversation…
          </div>
        ) : messages.length === 0 ? (
          <EmptyState
            icon={<Sparkles className="size-6" />}
            title="Ask your first question"
            description={`Questions are answered only from the indexed transcripts in ${course.title}, with the exact passage cited.`}
            action={
              lessons.length ? (
                <div className="flex flex-wrap justify-center gap-2">
                  {lessons.slice(0, 3).map((lesson) => (
                    <Button
                      key={lesson.id}
                      variant="outline"
                      size="sm"
                      onClick={() => setQuery(`What are the key ideas in “${lesson.title}”?`)}
                    >
                      {lesson.title}
                    </Button>
                  ))}
                </div>
              ) : (
                <Button asChild variant="outline">
                  <Link href={`/courses/${course.id}`}>Add transcripts first</Link>
                </Button>
              )
            }
          />
        ) : (
          <ul className="flex flex-col gap-6" aria-live="polite">
            {messages.map((message) => (
              <li key={message.id} className="chat-message">
                <span
                  className={`grid size-9 shrink-0 place-items-center rounded-full ring-1 ${
                    message.role === "user"
                      ? "bg-accent text-accent-foreground ring-border"
                      : "bg-primary text-primary-foreground ring-primary/20"
                  }`}
                >
                  {message.role === "user" ? (
                    <UserRound className="size-4" />
                  ) : (
                    <Bot className="size-4" />
                  )}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="mb-1.5 text-[0.68rem] font-semibold uppercase tracking-widest text-muted-foreground">
                    {message.role === "user" ? "You" : "CourseLens"}
                  </p>
                  <div className={`chat-bubble ${message.role === "assistant" ? "assistant-bubble" : "user-bubble"}`}>
                    {message.pending ? (
                      <div className="flex items-center gap-2 text-sm text-muted-foreground">
                        <Loader2 className="size-4 animate-spin" />
                        {status ?? "Generating a cited answer…"}
                      </div>
                    ) : message.error ? (
                      <div className="flex flex-col gap-3">
                        <p className="flex items-center gap-2 text-sm text-destructive">
                          <AlertCircle className="size-4" />
                          {message.error}
                        </p>
                        {lastQuery ? (
                          <Button
                            variant="outline"
                            size="sm"
                            className="self-start"
                            onClick={() => void send(lastQuery)}
                          >
                            Try again
                          </Button>
                        ) : null}
                      </div>
                    ) : (
                      <>
                        <p className="text-sm leading-7 whitespace-pre-wrap">{message.content}</p>
                        {message.answer?.abstained || !message.answer?.sources.length ? (
                          <p className="mt-3 text-xs text-muted-foreground">
                            No supporting source was found in the indexed transcripts for this
                            question.
                          </p>
                        ) : (
                          <CitationList sources={message.answer.sources} />
                        )}
                      </>
                    )}
                  </div>
                  {message.role === "assistant" && !message.pending && !message.error && message.answer ? (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {followUps(message.answer, course).map((suggestion) => (
                        <Button
                          key={suggestion}
                          variant="ghost"
                          size="sm"
                          className="rounded-full border border-border"
                          onClick={() => setQuery(suggestion)}
                        >
                          {suggestion}
                        </Button>
                      ))}
                    </div>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
        <div ref={endRef} />
      </div>

      <form
        className="chat-composer sticky bottom-4 mt-8 flex items-end gap-2 p-2"
        onSubmit={(event) => {
          event.preventDefault()
          void send(query)
        }}
      >
        <label htmlFor="chat-input" className="sr-only">
          Ask a question about {course.title}
        </label>
        <Textarea
          id="chat-input"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault()
              void send(query)
            }
          }}
          placeholder="Ask a question about this course…"
          rows={1}
          disabled={Boolean(status)}
          className="max-h-40 min-h-11 resize-none border-0 bg-transparent px-3 py-3 shadow-none focus-visible:ring-0 dark:bg-transparent"
        />
        <Button type="submit" size="icon" className="size-10 rounded-xl" disabled={Boolean(status) || !query.trim()}>
          {status ? <Loader2 className="animate-spin" /> : <Send />}
          <span className="sr-only">Send question</span>
        </Button>
      </form>
    </div>
  )
}
