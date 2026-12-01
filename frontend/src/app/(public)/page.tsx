import Link from "next/link"
import {
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  Check,
  Clock3,
  FileText,
  MessageCircle,
  SearchCheck,
  Sparkles,
} from "lucide-react"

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

const STEPS = [
  {
    number: "01",
    title: "Bring your lessons together",
    detail: "Create a course, add sections, and upload your SRT or VTT transcripts.",
  },
  {
    number: "02",
    title: "Ask the question you have",
    detail: "Search naturally across your material or narrow the answer to one lesson.",
  },
  {
    number: "03",
    title: "Follow the source",
    detail: "Read a grounded response, open the cited moment, and keep learning.",
  },
]

const WAVE_HEIGHTS = [9, 14, 7, 18, 12, 22, 10, 16, 8, 24, 13, 19, 9, 15, 23, 11, 17, 7, 20, 12, 16, 8, 21, 13, 18, 9, 15, 23, 11, 19, 7, 14, 22, 10, 17, 12, 20, 8, 16, 23, 11, 18]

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
                <Link href="/signin" className="marketing-cta">
                  Open your study space <ArrowRight className="size-4" />
                </Link>
                <Link href="#how-it-works" className="marketing-cta-secondary">
                  See how it works
                </Link>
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
            <div className="answer-preview">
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

              <div className="pt-5">
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.14em] text-white/45">
                  Your question
                </p>
                <p className="mt-2 text-sm leading-6 text-white/85">
                  Why does context matter when learning a new concept?
                </p>
              </div>

              <div className="mt-5 border-l-2 border-[#b5d7a3] pl-4">
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.14em] text-[#c8dfb5]">
                  From your lesson
                </p>
                <p className="mt-2 text-[0.94rem] leading-7 text-white/90">
                  Ideas become easier to understand when you can connect them to what came before.
                </p>
              </div>

              <div className="preview-source mt-5 p-3.5">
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

              <div className="mt-4 flex items-center justify-between text-[0.68rem] text-white/45">
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-1.5 rounded-full bg-[#a7c996]" />
                  Source linked
                </span>
                <span>Verify it in context</span>
              </div>
            </div>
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

      <section id="how-it-works" className="scroll-mt-24 border-y border-border bg-[#eff1e9] dark:bg-[#1a2520]">
        <div className="home-section">
          <Reveal>
            <p className="eyebrow">A simple rhythm</p>
            <h2 className="mt-4 max-w-xl font-display text-3xl font-semibold tracking-[-0.055em] sm:text-5xl">
              From transcript to “I get it.”
            </h2>
          </Reveal>
          <div className="mt-12 grid gap-9 md:grid-cols-3 md:gap-10">
            {STEPS.map(({ number, title, detail }, index) => (
              <Reveal key={number} delay={index * 70}>
                <article className="process-step">
                  <span className="font-mono text-xs font-medium tracking-[0.12em] text-primary">
                    {number}
                  </span>
                  <h3 className="mt-4 font-heading text-lg font-bold tracking-tight">{title}</h3>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">{detail}</p>
                </article>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      <section className="home-section">
        <div className="relative overflow-hidden rounded-[1.6rem] bg-[#203b33] px-6 py-10 text-white sm:px-10 sm:py-14">
          <div className="pointer-events-none absolute -right-20 -top-32 size-80 rounded-full border border-white/10" />
          <div className="pointer-events-none absolute -right-5 -top-20 size-64 rounded-full border border-white/10" />
          <div className="relative z-10 max-w-2xl">
            <p className="eyebrow inverse">Make your notes work harder</p>
            <h2 className="mt-4 font-display text-3xl font-semibold tracking-[-0.055em] sm:text-5xl">
              The answer is in there. Let’s find it.
            </h2>
            <p className="mt-4 max-w-xl text-sm leading-6 text-white/65 sm:text-base">
              Bring your course transcripts into one thoughtful workspace, and keep every answer
              connected to its source.
            </p>
            <Link href="/signin" className="marketing-cta marketing-cta-light mt-7">
              Get started with CourseLens <ArrowUpRight className="size-4" />
            </Link>
          </div>
        </div>
      </section>
    </>
  )
}
