"use client"

import { useEffect, useRef, useState } from "react"
import {
  ArrowRight,
  Bot,
  Check,
  Clock3,
  FileText,
  Send,
  Sparkles,
  UploadCloud,
  UserRound,
  Volume2,
} from "lucide-react"

import { Brand } from "@/components/brand"
import {
  LandingAnswerPreview,
} from "@/components/landing-answer-preview"
import { IngestionPanel } from "@/components/course-workspace"
import { CitationList } from "@/components/source-citations"
import { TranscriptFileRows } from "@/components/transcript-file-rows"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { formatBytes, MAX_FILE_BYTES } from "@/lib/upload"
import { useSceneTime } from "@webprodigies/flute"
import type { IngestionJob, SourceReference } from "@/lib/types"

const TOUR_COURSE = "Learning Foundations"
const SCENE_DURATION_MS = 56_000

const DEMO_SOURCE: SourceReference = {
  chunk_id: "demo-core-concepts-1208",
  course_id: "demo-learning-foundations",
  course_title: TOUR_COURSE,
  section_id: "demo-foundations",
  section_title: "Core concepts",
  lesson_id: "demo-lesson-03",
  lesson_title: "Lesson 03 · Core concepts",
  start_ms: 728_000,
  end_ms: 754_000,
  source_cue_sequences: [28, 29],
  chunk_metadata: {},
  excerpt:
    "Ideas become easier to understand when you can connect them to what came before.",
}

function progressBetween(timeMs: number, startMs: number, endMs: number) {
  return Math.max(0, Math.min(1, (timeMs - startMs) / (endMs - startMs)))
}

function revealBetween(timeMs: number, startMs: number, endMs: number) {
  const progress = progressBetween(timeMs, startMs, endMs)
  return progress * progress * (3 - 2 * progress)
}

function NarrationTrack() {
  const timeMs = useSceneTime()
  const audioRef = useRef<HTMLAudioElement>(null)
  const timeRef = useRef(timeMs)
  const previousTimeRef = useRef(timeMs)
  const [playbackError, setPlaybackError] = useState(false)

  useEffect(() => {
    timeRef.current = timeMs
  }, [timeMs])

  useEffect(() => {
    const interval = window.setInterval(() => {
      const audio = audioRef.current
      if (!audio) return

      const currentTime = timeRef.current
      const delta = currentTime - previousTimeRef.current
      previousTimeRef.current = currentTime

      if (currentTime <= 0) {
        audio.pause()
        audio.currentTime = 0
        return
      }

      const audioDuration =
        Number.isFinite(audio.duration) ? audio.duration : SCENE_DURATION_MS / 1000
      if (currentTime >= SCENE_DURATION_MS) {
        audio.pause()
        audio.currentTime = Math.min(audioDuration, SCENE_DURATION_MS / 1000)
        return
      }

      if (audio.ended || currentTime >= audioDuration * 1000) {
        audio.pause()
        audio.currentTime = audioDuration
        return
      }

      if (delta > 0 && delta <= 500) {
        const targetSeconds = currentTime / 1000
        if (Math.abs(audio.currentTime - targetSeconds) > 0.75) {
          audio.currentTime = targetSeconds
        }
        if (audio.paused) {
          void audio
            .play()
            .then(() => setPlaybackError(false))
            .catch(() => setPlaybackError(true))
        }
        return
      }

      audio.pause()
      if (delta > 500 || delta < 0) {
        audio.currentTime = Math.min(audioDuration, currentTime / 1000)
      }
    }, 100)

    return () => window.clearInterval(interval)
  }, [])

  const enableNarration = () => {
    const audio = audioRef.current
    if (!audio) return
    if (Number.isFinite(audio.duration)) {
      audio.currentTime = Math.min(audio.duration, timeRef.current / 1000)
    }
    void audio
      .play()
      .then(() => setPlaybackError(false))
      .catch(() => setPlaybackError(true))
  }

  return (
    <div className="mt-5 flex min-h-9 items-center gap-2 text-xs text-muted-foreground">
      <audio
        ref={audioRef}
        src="/audio/courselens-hero-narration.mp3"
        preload="auto"
        aria-label="CourseLens walkthrough narration"
        onError={() => setPlaybackError(true)}
      />
      <Volume2 className="size-4 shrink-0 text-primary" />
      <span>Narration synced to the scene</span>
      {playbackError ? (
        <Button type="button" variant="outline" size="sm" onClick={enableNarration}>
          Enable voice
        </Button>
      ) : null}
    </div>
  )
}

export function CourseLensIntroPanel() {
  const timeMs = useSceneTime()
  const answerOpacity = revealBetween(timeMs, 2_500, 3_700)
  const citationOpacity = revealBetween(timeMs, 4_800, 6_000)
  const footerOpacity = revealBetween(timeMs, 5_700, 6_700)

  return (
    <section
      className="workspace-panel grid grid-cols-[0.86fr_1.14fr] items-center gap-8 overflow-hidden bg-background p-8 text-foreground"
      style={{ width: 1120 }}
    >
      <div>
        <Brand />
        <span className="mono-pill mt-7">
          <span className="mono-dot" />
          Your course, in context
        </span>
        <h1 className="mt-6 font-display text-[2.65rem] font-semibold leading-[1.02] tracking-[-0.065em]">
          Understand the course.
          <span className="mt-1.5 block text-primary">Find the moment.</span>
        </h1>
        <p className="mt-5 max-w-md text-base leading-7 text-muted-foreground">
          CourseLens turns lecture transcripts into a study space you can explore. Ask a
          question, get an answer grounded in your course, and see exactly where it came from.
        </p>
        <div className="mt-6 flex flex-wrap items-center gap-2 text-xs font-medium text-muted-foreground">
          <span className="rounded-full bg-accent px-3 py-1.5 text-accent-foreground">
            SRT / VTT lessons
          </span>
          <ArrowRight className="size-3.5 text-primary" />
          <span className="rounded-full bg-accent px-3 py-1.5 text-accent-foreground">
            Grounded answers
          </span>
          <ArrowRight className="size-3.5 text-primary" />
          <span className="rounded-full bg-accent px-3 py-1.5 text-accent-foreground">
            Timestamp citations
          </span>
        </div>
        <NarrationTrack />
      </div>
      <div>
        <p className="eyebrow mb-3">A sample from your course</p>
        <LandingAnswerPreview
          answerOpacity={answerOpacity}
          citationOpacity={citationOpacity}
          footerOpacity={footerOpacity}
          style={{ boxSizing: "border-box", width: "100%" }}
        />
      </div>
    </section>
  )
}

export function TranscriptUploadTourPanel() {
  const timeMs = useSceneTime()
  const uploadProgress = progressBetween(timeMs, 11_775, 13_575)

  return (
    <section className="workspace-panel bg-background p-8 text-foreground" style={{ width: 1120 }}>
      <header className="flex items-start justify-between gap-6">
        <div>
          <p className="eyebrow">02 / Add your course material</p>
          <h2 className="mt-3 font-display text-4xl font-semibold tracking-[-0.06em]">
            Start with your transcripts.
          </h2>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">
            Upload subtitle files, give each lesson a clear title, and organize them into a
            course section.
          </p>
        </div>
        <Badge variant="secondary" className="shrink-0">
          Sample course
        </Badge>
      </header>

      <div className="mt-7 grid grid-cols-[1.1fr_0.9fr] gap-6">
        <div>
          <div className="flex min-h-40 flex-col items-center justify-center rounded-2xl border-2 border-dashed border-border bg-background/70 px-6 py-7 text-center">
            <span className="grid size-12 place-items-center rounded-full bg-primary/10 text-primary ring-1 ring-primary/20">
              <UploadCloud
                className="size-6"
                style={{ transform: `scale(${1 + uploadProgress * 0.12})` }}
              />
            </span>
            <span className="mt-3 font-medium">
              {uploadProgress < 1 ? "Adding your sample transcript" : "Transcript added"}
            </span>
            <span className="mt-1 text-sm text-muted-foreground">
              SRT or VTT · up to {formatBytes(MAX_FILE_BYTES)} per lesson
            </span>
            <div
              role="progressbar"
              aria-label="Sample transcript upload progress"
              aria-valuenow={Math.round(uploadProgress * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
              className="mt-4 h-1.5 w-3/4 overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full rounded-full bg-primary"
                style={{ width: `${Math.max(4, Math.round(uploadProgress * 100))}%` }}
              />
            </div>
          </div>

          <div
            className="mt-4 overflow-hidden rounded-2xl border border-border bg-card"
            style={{
              opacity: uploadProgress,
              transform: `translateY(${(1 - uploadProgress) * 14}px)`,
            }}
          >
            <TranscriptFileRows
              items={[
                {
                  title: "Lesson 03 · Core concepts",
                  fileName: "core_concepts.srt",
                  size: formatBytes(18_432),
                },
              ]}
            />
          </div>
        </div>

        <aside className="rounded-2xl border border-border bg-card p-5">
          <p className="eyebrow">Add lessons to</p>
          <div className="mt-3 flex items-center justify-between rounded-xl border border-input bg-background px-3.5 py-3 text-sm">
            <span className="font-medium">Foundations</span>
            <span className="text-muted-foreground" aria-hidden="true">⌄</span>
          </div>
          <div className="mt-5 rounded-xl bg-accent/65 p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-accent-foreground">
              {uploadProgress < 1 ? (
                <UploadCloud className="size-4" />
              ) : (
                <Check className="size-4" />
              )}
              {uploadProgress < 1 ? "Upload in progress" : "Ready to index"}
            </div>
            <p className="mt-2 text-xs leading-5 text-muted-foreground">
              CourseLens keeps the lesson title and subtitle timestamps attached to the transcript.
            </p>
          </div>
          <div className="mt-5 flex items-center gap-2 border-t border-border pt-4 text-xs text-muted-foreground">
            <FileText className="size-4 text-primary" />
            One SRT lesson selected
          </div>
        </aside>
      </div>

      <p className="mt-6 border-t border-border pt-4 text-sm leading-6 text-muted-foreground">
        Add transcripts lesson by lesson; CourseLens keeps the course, section, and source
        timestamps together.
      </p>
    </section>
  )
}

export function TranscriptIndexingTourPanel() {
  const timeMs = useSceneTime()
  const indexingProgress = progressBetween(timeMs, 24_125, 34_000)
  const progress = Math.round(12 + 83 * indexingProgress)
  const status = timeMs >= 29_400 ? "succeeded" : "processing"
  const jobs: IngestionJob[] = [
    {
      id: "demo-indexing-lesson-03",
      lesson_id: "demo-lesson-03",
      status,
      progress_percent: status === "succeeded" ? 100 : progress,
      attempts: 1,
      max_attempts: 3,
      error_message: null,
      updated_at: "2026-01-01T00:00:00Z",
    },
  ]

  return (
    <section className="workspace-panel bg-background p-8 text-foreground" style={{ width: 1120 }}>
      <header>
        <p className="eyebrow">03 / Build the lesson index</p>
        <h2 className="mt-3 font-display text-4xl font-semibold tracking-[-0.06em]">
          Keep every idea connected to its time.
        </h2>
        <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">
          CourseLens parses subtitle cues, groups them into timestamp-aware passages, and indexes
          those passages for course questions.
        </p>
      </header>

      <div className="mt-7 grid grid-cols-[0.9fr_1.1fr] items-center gap-7">
        <div className="flex flex-col gap-3">
          {[
            { icon: FileText, title: "Validate the transcript", detail: "SRT or VTT lesson file" },
            { icon: Clock3, title: "Preserve cue timing", detail: "Passages keep their source timestamps" },
            { icon: Sparkles, title: "Make lessons searchable", detail: "Ready for grounded course answers" },
          ].map(({ icon: Icon, title, detail }, index) => (
            <div key={title} className="flex items-center gap-3 rounded-xl border border-border bg-card p-3.5">
              <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-primary">
                <Icon className="size-4" />
              </span>
              <div>
                <p className="text-sm font-semibold">{title}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">{detail}</p>
              </div>
              <span className="ml-auto font-mono text-xs text-muted-foreground">
                0{index + 1}
              </span>
            </div>
          ))}
        </div>

        <div>
          <IngestionPanel
            jobs={jobs}
            lessonTitles={{ "demo-lesson-03": "Lesson 03 · Core concepts" }}
            onRetry={() => {}}
            retrying={null}
          />
          <p className="mt-3 text-center text-xs text-muted-foreground">
            Follow indexing status from the course workspace.
          </p>
        </div>
      </div>
    </section>
  )
}

export function CourseChatTourPanel() {
  const timeMs = useSceneTime()
  const questionProgress = revealBetween(timeMs, 36_440, 37_400)
  const answerProgress = revealBetween(timeMs, 42_000, 43_300)
  const citationProgress = revealBetween(timeMs, 47_500, 49_000)
  const searching = timeMs >= 38_000 && timeMs < 42_000

  return (
    <section className="workspace-panel bg-background p-8 text-foreground" style={{ width: 1120 }}>
      <header className="flex items-start justify-between gap-6">
        <div>
          <p className="eyebrow">04 / Ask and verify</p>
          <h2 className="mt-3 font-display text-4xl font-semibold tracking-[-0.06em]">
            Ask naturally. Follow the source.
          </h2>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">
            Answers use the indexed lessons and show the passage and timestamp they came from.
          </p>
        </div>
        <Badge variant="secondary" className="shrink-0">
          {TOUR_COURSE}
        </Badge>
      </header>

      <div className="mx-auto mt-6 flex max-w-4xl flex-col gap-4">
        <div
          className="chat-message"
          style={{
            opacity: questionProgress,
            transform: `translateY(${(1 - questionProgress) * 12}px)`,
          }}
        >
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground ring-1 ring-border">
            <UserRound className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="mb-1.5 text-[0.68rem] font-semibold uppercase tracking-widest text-muted-foreground">
              You
            </p>
            <div className="chat-bubble user-bubble">
              <p className="text-sm leading-6">
                Why does context matter when learning a new concept?
              </p>
            </div>
          </div>
        </div>

        {searching ? (
          <div className="ml-12 flex items-center gap-2 text-xs text-muted-foreground">
            <span className="size-1.5 animate-pulse rounded-full bg-primary" />
            Finding relevant lesson passages
          </div>
        ) : null}

        <div
          className="chat-message"
          style={{
            opacity: answerProgress,
            transform: `translateY(${(1 - answerProgress) * 12}px)`,
          }}
        >
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground ring-1 ring-primary/20">
            <Bot className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="mb-1.5 text-[0.68rem] font-semibold uppercase tracking-widest text-muted-foreground">
              CourseLens
            </p>
            <div className="chat-bubble assistant-bubble">
              <p className="text-sm leading-7">
                Ideas become easier to understand when you can connect them to what came before.
              </p>
              <div
                style={{
                  opacity: citationProgress,
                  transform: `translateY(${(1 - citationProgress) * 10}px)`,
                }}
              >
                <CitationList sources={[DEMO_SOURCE]} />
              </div>
            </div>
          </div>
        </div>

        <div className="chat-composer flex items-end gap-2 p-2">
          <Textarea
            readOnly
            aria-label={`Ask a question about ${TOUR_COURSE}`}
            placeholder="Ask a question about this course…"
            rows={1}
            className="max-h-40 min-h-11 resize-none border-0 bg-transparent px-3 py-3 shadow-none focus-visible:ring-0 dark:bg-transparent"
          />
          <Button type="button" size="icon" className="size-10 rounded-xl" disabled>
            <Send />
            <span className="sr-only">Send question</span>
          </Button>
        </div>
      </div>
      <div className="mt-5 flex items-center justify-center gap-2 text-xs text-muted-foreground">
        <Check className="size-3.5 text-primary" />
        Sample conversation · citations are lesson-backed demo data
      </div>
    </section>
  )
}
