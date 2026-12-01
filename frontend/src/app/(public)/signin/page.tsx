"use client"

import { signIn } from "next-auth/react"
import { ArrowRight, BookOpen, CheckCircle2, ShieldCheck } from "lucide-react"

import { Button } from "@/components/ui/button"

/** Send people back to the page that triggered sign-in, else to the library. */
function workspaceDestination() {
  const { origin, search } = window.location
  const callback = new URLSearchParams(search).get("callbackUrl")
  if (!callback) return "/library"
  try {
    const url = new URL(callback, origin)
    const allowed =
      url.origin === origin &&
      (url.pathname === "/library" || /^\/courses\/[^/]+(?:\/chat)?\/?$/.test(url.pathname))
    if (allowed) return url.pathname + url.search + url.hash
  } catch {
    // An invalid or stale sign-in link still leads to the library.
  }
  return "/library"
}

export default function SignInPage() {
  return (
    <section className="mx-auto grid min-h-[calc(100dvh-13rem)] w-[min(100%-2rem,66rem)] items-center py-10 sm:w-[min(100%-3rem,66rem)] sm:py-16">
      <div className="grid overflow-hidden rounded-[1.6rem] border border-border bg-card shadow-[0_35px_90px_-58px_rgb(23_56_42/38%)] md:grid-cols-[1.05fr_0.95fr]">
        <div className="relative hidden min-h-112 flex-col justify-between overflow-hidden bg-[#203b33] p-9 text-white md:flex lg:p-12">
          <div className="pointer-events-none absolute -right-28 -top-20 size-80 rounded-full border border-white/10" />
          <div className="pointer-events-none absolute -right-12 top-3 size-64 rounded-full border border-white/10" />
          <div className="relative z-10">
            <span className="grid size-12 place-items-center rounded-2xl bg-white/10 text-[#d3e6bf]">
              <BookOpen className="size-5" />
            </span>
            <p className="eyebrow inverse mt-8">A calmer way to study</p>
            <h1 className="mt-4 max-w-sm font-display text-4xl font-semibold tracking-[-0.06em] lg:text-5xl">
              Pick up where curiosity starts.
            </h1>
            <p className="mt-4 max-w-sm text-sm leading-6 text-white/65">
              Your courses, transcripts, and cited answers—together in one focused space.
            </p>
          </div>
          <div className="relative z-10 space-y-3 border-t border-white/15 pt-5">
            <p className="flex items-center gap-2 text-xs text-white/75">
              <CheckCircle2 className="size-4 text-[#c5dda9]" /> Your library stays organized by course
            </p>
            <p className="flex items-center gap-2 text-xs text-white/75">
              <CheckCircle2 className="size-4 text-[#c5dda9]" /> Answers point back to lesson moments
            </p>
          </div>
        </div>

        <div className="flex min-h-112 flex-col justify-center p-6 sm:p-10 lg:p-12">
          <span className="grid size-11 place-items-center rounded-xl bg-accent text-primary md:hidden">
            <BookOpen className="size-5" />
          </span>
          <p className="eyebrow mt-6 md:mt-0">Welcome back</p>
          <h2 className="mt-3 font-display text-3xl font-semibold tracking-[-0.06em] sm:text-4xl">
            Sign in to CourseLens
          </h2>
          <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
            Use your organization&apos;s account to open your course library and study workspace.
          </p>
          <Button
            className="mt-8 h-12 w-full rounded-xl text-sm font-semibold"
            onClick={() => void signIn("courselens-oidc", { redirectTo: workspaceDestination() })}
          >
            Continue with SSO <ArrowRight className="size-4" />
          </Button>
          <p className="mt-4 flex items-center justify-center gap-2 text-xs text-muted-foreground">
            <ShieldCheck className="size-3.5 text-primary" />
            Secure sign-in through your organization
          </p>
          <p className="mt-10 border-t border-border pt-5 text-xs leading-5 text-muted-foreground">
            Need access? Contact your workspace administrator.
          </p>
        </div>
      </div>
    </section>
  )
}
