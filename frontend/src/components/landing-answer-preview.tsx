import type { CSSProperties } from "react"
import { Clock3, FileText, Sparkles } from "lucide-react"

const WAVE_HEIGHTS = [
  9, 14, 7, 18, 12, 22, 10, 16, 8, 24, 13, 19, 9, 15, 23, 11, 17, 7, 20, 12, 16, 8, 21, 13,
  18, 9, 15, 23, 11, 19, 7, 14, 22, 10, 17, 12, 20, 8, 16, 23, 11, 18,
]

export function AnswerPreviewHeader() {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-white/10 pb-4">
      <div className="flex items-center gap-2.5">
        <span className="grid size-8 place-items-center rounded-lg bg-white/10 text-[#d3e6bf]">
          <Sparkles className="size-4" />
        </span>
        <div>
          <p className="text-sm font-semibold">CourseLens answer</p>
          <p className="mt-0.5 text-[0.68rem] text-white/55">A sample from your course</p>
        </div>
      </div>
      <span className="rounded-full border border-white/10 px-2.5 py-1 text-[0.62rem] tracking-wide text-[#c8dfb5]">
        GROUNDED
      </span>
    </div>
  )
}

export function AnswerPreviewQuestion() {
  return (
    <div>
      <p className="text-[0.65rem] font-semibold uppercase tracking-[0.14em] text-white/45">
        Your question
      </p>
      <p className="mt-2 text-sm leading-6 text-white/85">
        Why does context matter when learning a new concept?
      </p>
    </div>
  )
}

export function AnswerPreviewAnswer() {
  return (
    <div className="border-l-2 border-[#b5d7a3] pl-4">
      <p className="text-[0.65rem] font-semibold uppercase tracking-[0.14em] text-[#c8dfb5]">
        From your lesson
      </p>
      <p className="mt-2 text-[0.94rem] leading-7 text-white/90">
        Ideas become easier to understand when you can connect them to what came before.
      </p>
    </div>
  )
}

export function AnswerPreviewCitation() {
  return (
    <div className="preview-source p-3.5">
      <div className="flex items-start gap-3">
        <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-white/10 text-[#c8dfb5]">
          <FileText className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="truncate text-xs font-semibold">Lesson 03 · Core concepts</p>
            <span className="inline-flex items-center gap-1.5 rounded-md bg-white/10 px-2 py-1 font-mono text-[0.65rem] text-[#d5e7c7]">
              <Clock3 className="size-3" /> 12:08
            </span>
          </div>
          <p className="mt-1 text-[0.7rem] leading-5 text-white/55">
            Cited passage from the uploaded transcript
          </p>
          <div className="preview-wave mt-2" aria-hidden="true">
            {WAVE_HEIGHTS.map((height, index) => (
              <span key={index} style={{ height }} />
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export function AnswerPreviewFooter() {
  return (
    <div className="flex items-center justify-between text-[0.68rem] text-white/45">
      <span className="inline-flex items-center gap-1.5">
        <span className="size-1.5 rounded-full bg-[#a7c996]" />
        Source linked
      </span>
      <span>Verify it in context</span>
    </div>
  )
}

export function LandingAnswerPreview({
  answerOpacity = 1,
  citationOpacity = 1,
  footerOpacity = 1,
  style,
}: {
  answerOpacity?: number
  citationOpacity?: number
  footerOpacity?: number
  style?: CSSProperties
}) {
  return (
    <div className="answer-preview" style={style}>
      <AnswerPreviewHeader />
      <div className="pt-5">
        <AnswerPreviewQuestion />
      </div>
      <div className="mt-5" style={{ opacity: answerOpacity }}>
        <AnswerPreviewAnswer />
      </div>
      <div className="mt-5" style={{ opacity: citationOpacity }}>
        <AnswerPreviewCitation />
      </div>
      <div className="mt-4" style={{ opacity: footerOpacity }}>
        <AnswerPreviewFooter />
      </div>
    </div>
  )
}
