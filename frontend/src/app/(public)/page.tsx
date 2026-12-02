import {
  BookOpenCheck,
  Check,
  Clock3,
  FileText,
  MessageCircle,
  Play,
  SearchCheck,
} from "lucide-react"

import { HowItWorksVideoDialog } from "@/components/how-it-works-video-dialog"
import { LandingAnswerPreview } from "@/components/landing-answer-preview"
import { Reveal } from "@/components/motion"

const FEATURES = [
  {
    icon: SearchCheck,
    title: "Answers with receipts",
    detail:
      "Each response is grounded in your uploaded transcripts and points back to the source passage.",
  },
  {
    icon: Clock3,
    title: "A timestamp, not a dead end",
    detail:
      "Jump straight to the lesson moment behind an idea instead of scrubbing through an entire lecture.",
  },
  {
    icon: BookOpenCheck,
    title: "Your courses stay organized",
    detail:
      "Group transcripts into courses and sections, then ask across a whole course or one lesson.",
  },
]

export default function LandingPage() {
  return (
    <>
      <section className="home-hero">
        <div className="home-grid">
          <div className="relative z-10">
            <Reveal>
              <span className="mono-pill">
                <span className="mono-dot" />
                A better way to study your courses
              </span>
            </Reveal>
            <Reveal delay={70}>
              <h1 className="hero-headline mt-7">
                Understand the course.
                <span className="mt-2 block text-primary">Find the moment.</span>
              </h1>
            </Reveal>
            <Reveal delay={140}>
              <p className="mt-6 max-w-136 text-base leading-7 text-muted-foreground sm:text-lg sm:leading-8">
                CourseLens turns lecture transcripts into a study space you can actually explore.
                Ask a question, get a grounded answer, and see exactly where it came from.
              </p>
            </Reveal>
            <Reveal delay={210}>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <HowItWorksVideoDialog triggerClassName="marketing-cta">
                  See how it works <Play className="size-4" />
                </HowItWorksVideoDialog>
              </div>
            </Reveal>
            <Reveal delay={280}>
              <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted-foreground">
                <span className="inline-flex items-center gap-2">
                  <Check className="size-3.5 text-primary" /> SRT and VTT transcripts
                </span>
                <span className="inline-flex items-center gap-2">
                  <Check className="size-3.5 text-primary" /> Lesson-level citations
                </span>
              </div>
            </Reveal>
          </div>

          <Reveal delay={160} className="relative mx-auto w-full max-w-116">
            <div className="absolute inset-0 -z-10 rounded-4xl bg-[radial-gradient(ellipse_at_center,color-mix(in_srgb,var(--primary)_12%,transparent),transparent_68%)]" />
            <LandingAnswerPreview />
            <div className="pointer-events-none absolute -bottom-5 -left-7 hidden items-center gap-3 rounded-xl border border-border bg-card px-4 py-3 shadow-lg sm:flex">
              <span className="grid size-9 place-items-center rounded-lg bg-accent text-primary">
                <MessageCircle className="size-4" />
              </span>
              <div>
                <p className="text-xs font-semibold">One course. Better questions.</p>
                <p className="mt-0.5 text-[0.68rem] text-muted-foreground">Built around your material</p>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      <section className="border-y border-border bg-card/55">
        <div className="mx-auto grid w-[min(100%-2.5rem,74rem)] gap-5 py-6 sm:grid-cols-3 sm:gap-8">
          {[
            { icon: FileText, title: "Your transcripts", text: "Course material, brought together" },
            { icon: MessageCircle, title: "Your questions", text: "Natural-language study, at your pace" },
            { icon: Clock3, title: "Your citations", text: "Answers connected to lesson moments" },
          ].map(({ icon: Icon, title, text }) => (
            <div key={title} className="flex items-center gap-3">
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-primary">
                <Icon className="size-[1.05rem]" />
              </span>
              <div>
                <p className="text-sm font-semibold">{title}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section id="why-courselens" className="home-section scroll-mt-24">
        <Reveal>
          <p className="eyebrow">Built for understanding</p>
          <div className="mt-4 flex flex-col justify-between gap-5 md:flex-row md:items-end">
            <h2 className="max-w-2xl font-display text-3xl font-semibold tracking-[-0.055em] sm:text-5xl">
              Less hunting through lectures. More connecting the ideas.
            </h2>
            <p className="max-w-sm text-sm leading-6 text-muted-foreground">
              CourseLens keeps answers close to the material they came from, so it is easier to
              check, revisit, and keep going.
            </p>
          </div>
        </Reveal>
        <div className="mt-12 grid gap-8 md:grid-cols-3 md:gap-10">
          {FEATURES.map(({ icon: Icon, title, detail }, index) => (
            <Reveal key={title} delay={index * 70}>
              <article className="feature-card">
                <span className="feature-icon">
                  <Icon className="size-[1.2rem]" />
                </span>
                <h3 className="mt-5 font-heading text-lg font-bold tracking-tight">{title}</h3>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">{detail}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </section>

    </>
  )
}
