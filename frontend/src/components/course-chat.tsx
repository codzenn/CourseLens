"use client";

import Link from "next/link";
import {
  ArrowLeft,
  BookOpen,
  Check,
  ChevronDown,
  CircleAlert,
  Clock3,
  LoaderCircle,
  MessageCircle,
  Plus,
  Send,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { courseApi, streamChat } from "@/lib/api";
import type { ChatMessage, Course, GroundedAnswer } from "@/lib/types";
import { SourceList } from "@/components/source-citation";

type ConversationSummary = {
  id: string;
  updatedAt: string;
};

function isConversationSummary(value: unknown): value is ConversationSummary {
  if (typeof value !== "object" || value === null) return false;
  return "id" in value && typeof value.id === "string" &&
    "updatedAt" in value && typeof value.updatedAt === "string";
}

type DisplayMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  answer: GroundedAnswer | null;
};

const STARTERS = [
  "What are the main ideas in this course?",
  "Explain a concept from one of the lessons",
  "What should I review before moving on?",
];

function mapMessages(messages: ChatMessage[]): DisplayMessage[] {
  return messages.map((message) => ({
    id: message.id,
    role: message.role,
    content: message.content,
    answer: message.answer,
  }));
}

function historyKey(courseId: string) {
  return `courselens:conversations:${courseId}`;
}

function activeKey(courseId: string) {
  return `courselens:active-conversation:${courseId}`;
}

export function CourseChat({ courseId }: { courseId: string }) {
  const [course, setCourse] = useState<Course | null>(null);
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [history, setHistory] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [lessonId, setLessonId] = useState("");
  const [query, setQuery] = useState("");
  const [loadingCourse, setLoadingCourse] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [status, setStatus] = useState("Finding relevant lessons…");
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const loadCourse = useCallback(async () => {
    setLoadingCourse(true);
    setLoadError(null);
    try {
      setCourse(await courseApi.getCourse(courseId));
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not load this course.";
      setLoadError(message);
      toast.error(message);
    } finally {
      setLoadingCourse(false);
    }
  }, [courseId]);

  const openConversation = useCallback(async (id: string | null) => {
    setConversationId(id);
    setError(null);
    setMessages([]);
    if (!id) {
      return;
    }
    setLoadingMessages(true);
    try {
      const conversation = await courseApi.getConversation(id);
      if (conversation.course_id !== courseId) {
        throw new Error("That conversation belongs to a different course.");
      }
      const stored = await courseApi.getMessages(id);
      setMessages(mapMessages(stored));
      try {
        window.localStorage.setItem(activeKey(courseId), id);
      } catch {
        toast.error("Conversation is loaded, but this browser could not save its selection.");
      }
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not load this conversation.";
      setError(message);
      toast.error(message);
    } finally {
      setLoadingMessages(false);
    }
  }, [courseId]);

  useEffect(() => {
    let cancelled = false;
    courseApi.getCourse(courseId)
      .then((result) => {
        if (!cancelled) setCourse(result);
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        const message = cause instanceof Error ? cause.message : "Could not load this course.";
        setLoadError(message);
        toast.error(message);
      })
      .finally(() => {
        if (!cancelled) setLoadingCourse(false);
      });
    return () => { cancelled = true; };
  }, [courseId]);

  useEffect(() => {
    let cancelled = false;
    try {
      const storedHistory = window.localStorage.getItem(historyKey(courseId));
      if (storedHistory) {
        const parsed: unknown = JSON.parse(storedHistory);
        if (Array.isArray(parsed)) {
          const restored = parsed.filter(isConversationSummary);
          void Promise.resolve().then(() => {
            if (!cancelled) setHistory(restored);
          });
        }
      }
      const active = window.localStorage.getItem(activeKey(courseId));
      if (active) {
        void Promise.resolve().then(() => {
          if (!cancelled) void openConversation(active);
        });
      }
    } catch {
      toast.error("Saved conversation history could not be read from this browser.");
    }
    return () => { cancelled = true; };
  }, [courseId, openConversation]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  function rememberConversation(id: string) {
    const next = [
      { id, updatedAt: new Date().toISOString() },
      ...history.filter((item) => item.id !== id),
    ].slice(0, 12);
    setHistory(next);
    try {
      window.localStorage.setItem(historyKey(courseId), JSON.stringify(next));
      window.localStorage.setItem(activeKey(courseId), id);
    } catch {
      toast.error("Your answer is ready, but this browser could not save the conversation shortcut.");
    }
    setConversationId(id);
  }

  function startNewConversation() {
    setConversationId(null);
    setMessages([]);
    setError(null);
    try {
      window.localStorage.removeItem(activeKey(courseId));
    } catch {
      toast.error("A new conversation was started, but the previous selection could not be cleared.");
    }
    textareaRef.current?.focus();
  }

  async function submitQuestion(text = query, appendUser = true) {
    const cleanQuery = text.trim();
    if (!cleanQuery || sending) return;
    setQuery("");
    setError(null);
    if (appendUser) {
      setMessages((current) => [
        ...current,
        { id: `pending-user-${Date.now()}`, role: "user", content: cleanQuery, answer: null },
      ]);
    }
    setSending(true);
    setStatus("Finding relevant lessons…");
    try {
      const finalResponse = await streamChat(
        courseId,
        {
          query: cleanQuery,
          lesson_id: lessonId || null,
          conversation_id: conversationId,
        },
        (nextStatus) => {
          setStatus(nextStatus === "generating" ? "Checking course evidence…" : "Preparing your answer…");
        },
      );
      rememberConversation(finalResponse.conversation_id);
      setMessages((current) => [
        ...current,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: finalResponse.answer.answer,
          answer: finalResponse.answer,
        },
      ]);
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Your question could not be answered right now.";
      setError(message);
      toast.error(message);
    } finally {
      setSending(false);
    }
  }

  const lessons = course?.sections.flatMap((section) =>
    section.lessons.map((lesson) => ({ ...lesson, sectionTitle: section.title })),
  ) ?? [];

  if (loadingCourse) {
    return <div className="mx-auto max-w-310 animate-pulse px-5 py-10 sm:px-8"><div className="mb-5 h-4 w-32 rounded bg-[#e8ebf0]" /><div className="h-[68vh] rounded-2xl bg-white" /></div>;
  }
  if (loadError || !course) {
    return <div className="mx-auto max-w-xl px-5 py-20 text-center"><CircleAlert size={28} className="mx-auto text-[#c66a5e]" /><h1 className="mt-4 text-xl font-bold text-[#263244]">Course unavailable</h1><p role="alert" className="mt-2 text-sm text-[#8490a0]">{loadError ?? "This course could not be found."}</p><div className="mt-5 flex justify-center gap-3"><button onClick={() => void loadCourse()} className="rounded-xl bg-[#4667e8] px-4 py-2.5 text-xs font-bold text-white">Try again</button><Link href="/" className="inline-flex rounded-xl border border-[#e5e9f0] px-4 py-2.5 text-xs font-bold text-[#657286]">Back to library</Link></div></div>;
  }

  return (
    <div className="mx-auto flex h-[calc(100vh-60px)] max-w-355 flex-col px-4 pb-4 pt-5 sm:px-7 lg:h-screen lg:px-9 lg:pt-7">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <Link href={`/courses/${courseId}`} className="mb-1.5 inline-flex items-center gap-1.5 text-[10px] font-semibold text-[#8994a3] hover:text-[#4667e8]">
            <ArrowLeft size={12} /> {course.title}
          </Link>
          <h1 className="flex items-center gap-2 text-[20px] font-bold tracking-[-0.045em] text-[#202b3a] sm:text-[23px]">
            <span className="grid size-8 place-items-center rounded-[11px] bg-[#edf1ff] text-[#536fe6]"><Sparkles size={16} /></span>
            Course assistant
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <label className="relative">
            <select
              aria-label="Conversation history"
              value={conversationId ?? ""}
              onChange={(event) => void openConversation(event.target.value || null)}
              disabled={sending || loadingMessages}
              className="h-9 max-w-47.5 appearance-none rounded-lg border border-[#e6e9ef] bg-white pl-3 pr-7 text-[10px] font-semibold text-[#657286] focus:border-[#9aaafa] focus:outline-none disabled:opacity-60"
            >
              <option value="">Current conversation</option>
              {history.map((item) => (
                <option key={item.id} value={item.id}>
                  Conversation · {new Date(item.updatedAt).toLocaleDateString()}
                </option>
              ))}
            </select>
            <ChevronDown size={12} className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[#98a2af]" />
          </label>
          <button onClick={startNewConversation} disabled={sending || loadingMessages} className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#4667e8] px-3 text-[10px] font-bold text-white transition hover:bg-[#3352cc] disabled:cursor-not-allowed disabled:opacity-60">
            <Plus size={13} /> New chat
          </button>
        </div>
      </div>

      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[250px_minmax(0,1fr)]">
        <aside className="hidden min-h-0 overflow-hidden rounded-[20px] border border-[#e8ebf0] bg-white lg:flex lg:flex-col">
          <div className="border-b border-[#eff1f4] p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-[#98a2af]">Course content</p>
            <p className="mt-1 truncate text-[12px] font-bold text-[#374457]">{course.title}</p>
          </div>
          <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto p-3">
            <label className="mb-3 block">
              <span className="mb-1.5 block text-[9px] font-bold uppercase tracking-widest text-[#a1aab5]">Answer from</span>
              <select value={lessonId} onChange={(event) => setLessonId(event.target.value)} disabled={sending} aria-label="Filter chat by lesson" className="h-9 w-full rounded-lg border border-[#e8ebf0] bg-white px-2.5 text-[10px] text-[#5d697a] focus:border-[#9aaafa] focus:outline-none disabled:opacity-60">
                <option value="">All lessons</option>
                {lessons.map((lesson) => <option key={lesson.id} value={lesson.id}>{lesson.title}</option>)}
              </select>
            </label>
            {course.sections.length ? course.sections.map((section) => (
              <div key={section.id} className="mb-4">
                <p className="mb-1.5 truncate px-2 text-[10px] font-bold text-[#6d7888]">{section.title}</p>
                {section.lessons.length ? section.lessons.map((lesson) => (
                  <button key={lesson.id} onClick={() => setLessonId((current) => current === lesson.id ? "" : lesson.id)} className={`flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left transition ${lessonId === lesson.id ? "bg-[#f0f3ff] text-[#4c66d3]" : "text-[#909aa8] hover:bg-[#f8f9fb] hover:text-[#596779]"}`}>
                    <BookOpen size={12} className="shrink-0" />
                    <span className="truncate text-[10px] font-medium">{lesson.title}</span>
                    {lessonId === lesson.id && <Check size={12} className="ml-auto shrink-0" />}
                  </button>
                )) : <p className="px-2 py-1 text-[9px] text-[#a6aeb8]">No lessons yet</p>}
              </div>
            )) : (
              <div className="rounded-xl bg-[#f8f9fb] p-3 text-[10px] leading-5 text-[#8b96a5]">
                Upload lesson transcripts to ask questions grounded in course content.
                <Link href={`/courses/${courseId}`} className="mt-2 inline-flex items-center gap-1 font-bold text-[#536fe6]">Add lessons <ChevronDown size={11} className="-rotate-90" /></Link>
              </div>
            )}
          </div>
          <div className="border-t border-[#eff1f4] p-3">
            <Link href={`/courses/${courseId}`} className="flex items-center gap-2 rounded-lg px-2 py-2 text-[10px] font-semibold text-[#8a95a4] hover:bg-[#f8f9fb] hover:text-[#4c66d3]"><Clock3 size={13} /> Manage lessons</Link>
          </div>
        </aside>

        <section className="flex min-h-0 flex-col overflow-hidden rounded-[20px] border border-[#e8ebf0] bg-white">
          <div className="flex items-center justify-between border-b border-[#eff1f4] px-4 py-3 sm:px-6">
            <div className="flex items-center gap-2.5">
              <span className="grid size-8 place-items-center rounded-[11px] bg-[#edf1ff] text-[#536fe6]"><MessageCircle size={15} /></span>
              <div>
                <p className="text-[11px] font-bold text-[#3d4a5d]">{course.title}</p>
                <p className="mt-0.5 text-[9px] text-[#99a2ae]">
                  {lessonId ? `Filtered to ${lessons.find((lesson) => lesson.id === lessonId)?.title ?? "selected lesson"}` : "Grounded in your lesson transcripts"}
                </p>
              </div>
            </div>
            <span className="hidden items-center gap-1.5 rounded-full bg-[#eef8f3] px-2.5 py-1 text-[9px] font-bold text-[#4b9a75] sm:inline-flex">
              <span className="size-1.5 rounded-full bg-[#52b785]" /> Sources verified
            </span>
          </div>

          <div ref={scrollRef} className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-7 sm:py-7" aria-live="polite">
            {loadingMessages ? (
              <div className="flex h-full items-center justify-center gap-2 text-xs text-[#8d98a7]"><LoaderCircle size={15} className="animate-spin" /> Loading conversation…</div>
            ) : messages.length === 0 ? (
              <div className="mx-auto flex min-h-full max-w-162.5 flex-col justify-center">
                <div className="mb-5 grid size-12 place-items-center rounded-2xl bg-[#edf1ff] text-[#536fe6]"><Sparkles size={22} /></div>
                <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#6479d4]">Your course, in context</p>
                <h2 className="mt-2 text-[25px] font-bold leading-tight tracking-[-0.055em] text-[#202b3a] sm:text-[30px]">What would you like to understand?</h2>
                <p className="mt-2 max-w-lg text-[12px] leading-6 text-[#8792a1]">Ask a question and CourseLens will look through your lesson transcripts, then show exactly where the answer came from.</p>
                <div className="mt-6 grid gap-2 sm:grid-cols-3">
                  {STARTERS.map((starter) => (
                    <button key={starter} onClick={() => setQuery(starter)} className="rounded-xl border border-[#e8ebf0] bg-[#fcfcfd] p-3 text-left text-[10px] font-semibold leading-5 text-[#657286] transition hover:border-[#cbd5f7] hover:bg-[#f8f9ff] hover:text-[#4b64cf]">
                      {starter}<span className="mt-1 block text-[9px] font-medium text-[#9ca5b1]">Click to use prompt</span>
                    </button>
                  ))}
                </div>
                {!lessons.length && (
                  <Link href={`/courses/${courseId}`} className="mt-5 inline-flex w-fit items-center gap-2 rounded-lg bg-[#f0f3ff] px-3 py-2 text-[10px] font-bold text-[#536fe6]">
                    <BookOpen size={13} /> Upload lesson transcripts <ChevronDown size={12} className="-rotate-90" />
                  </Link>
                )}
              </div>
            ) : (
              <div className="mx-auto max-w-190 space-y-6">
                {messages.map((message) => (
                  <div key={message.id} className={message.role === "user" ? "flex justify-end" : "flex items-start gap-3"}>
                    {message.role === "assistant" && (
                      <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-[11px] bg-[#edf1ff] text-[#536fe6]"><Sparkles size={15} /></span>
                    )}
                    <div className={message.role === "user" ? "max-w-[84%] rounded-[18px] rounded-br-md bg-[#4667e8] px-4 py-3 text-[12px] leading-6 text-white sm:max-w-[75%]" : "min-w-0 flex-1 pt-0.5"}>
                      {message.role === "assistant" ? (
                        <>
                          {message.answer?.abstained && <div className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-[#fff7e9] px-2.5 py-1 text-[9px] font-bold text-[#ad7b2c]"><CircleAlert size={11} /> Not enough course evidence</div>}
                          {message.answer?.sections.length ? (
                            <div className="space-y-3">
                              {message.answer.sections.map((section, index) => (
                                <div key={`${section.heading}-${index}`}>
                                  {section.heading && <h3 className="mb-1 text-[12px] font-bold text-[#394658]">{section.heading}</h3>}
                                  <p className="whitespace-pre-wrap text-[12px] leading-[1.8] text-[#566274]">{section.content}</p>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <p className="whitespace-pre-wrap text-[12px] leading-[1.85] text-[#566274]">{message.content}</p>
                          )}
                          {message.answer && <SourceList sources={message.answer.sources} />}
                        </>
                      ) : (
                        <p className="whitespace-pre-wrap">{message.content}</p>
                      )}
                    </div>
                  </div>
                ))}
                {sending && (
                  <div className="flex items-start gap-3">
                    <span className="grid size-8 shrink-0 place-items-center rounded-[11px] bg-[#edf1ff] text-[#536fe6]"><Sparkles size={15} /></span>
                    <div className="flex items-center gap-2 pt-2 text-[11px] text-[#8b96a5]"><LoaderCircle size={14} className="animate-spin text-[#6684f4]" />{status}</div>
                  </div>
                )}
                {error && <div role="alert" className="ml-11 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#f1d8d4] bg-[#fff9f8] px-3 py-2.5 text-[10px] text-[#a24e43]"><span>{error}</span><button onClick={() => { const lastUser = [...messages].reverse().find((message) => message.role === "user"); if (lastUser) void submitQuestion(lastUser.content, false); }} className="font-bold underline underline-offset-2">Retry</button></div>}
              </div>
            )}
          </div>

          <div className="border-t border-[#eff1f4] bg-white px-3 py-3 sm:px-6 sm:py-4">
            {error && messages.length === 0 && <p role="alert" className="mb-2 text-[10px] text-[#b74a3d]">{error}</p>}
            <form
              onSubmit={(event) => { event.preventDefault(); void submitQuestion(); }}
              className="mx-auto flex max-w-190 items-end gap-2 rounded-2xl border border-[#e3e7ed] bg-[#fcfcfd] p-2 transition focus-within:border-[#a8b7f5] focus-within:bg-white focus-within:shadow-[0_0_0_3px_rgba(70,103,232,0.07)]"
            >
              <textarea
                ref={textareaRef}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void submitQuestion();
                  }
                }}
                aria-label="Ask a question about this course"
                placeholder={lessons.length ? "Ask a question about your course…" : "Upload a lesson transcript to start asking questions"}
                disabled={!lessons.length || sending || loadingMessages}
                rows={1}
                className="max-h-28 min-h-10 flex-1 resize-y bg-transparent px-2.5 py-2 text-[12px] leading-5 text-[#344054] placeholder:text-[#a3acb8] focus:outline-none disabled:cursor-not-allowed"
              />
              <button
                type="submit"
                aria-label="Send question"
                disabled={!query.trim() || sending || !lessons.length}
                className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#4667e8] text-white transition hover:bg-[#3352cc] disabled:cursor-not-allowed disabled:bg-[#dfe4f4] disabled:text-[#a0aac5]"
              >
                {sending ? <LoaderCircle size={16} className="animate-spin" /> : <Send size={15} />}
              </button>
            </form>
            <p className="mx-auto mt-2 max-w-190 text-center text-[9px] text-[#a3acb8]">Answers are based on indexed lesson transcripts. Press Enter to send · Shift + Enter for a new line.</p>
          </div>
        </section>
      </div>
    </div>
  );
}
