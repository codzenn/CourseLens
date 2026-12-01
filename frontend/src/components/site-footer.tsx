import Link from "next/link"

import { Brand } from "@/components/brand"

const FOOTER_YEAR = 2026

export function SiteFooter() {
  return (
    <footer className="relative mt-16 border-t border-border bg-card/40 pt-12">
      <div className="mx-auto grid w-[min(100%-2.5rem,74rem)] gap-10 md:grid-cols-[1.5fr_1fr_1fr]">
        <div>
          <Brand />
          <p className="mt-4 max-w-sm text-sm leading-6 text-muted-foreground">
            Ask across your course transcripts and land on the exact moment the answer came from.
          </p>
        </div>
        <div>
          <h3 className="eyebrow">Explore</h3>
          <ul className="mt-4 space-y-3 text-sm text-muted-foreground">
            <li>
              <Link href="/#how-it-works" className="transition-colors hover:text-foreground">
                How it works
              </Link>
            </li>
            <li>
              <Link href="/#why-courselens" className="transition-colors hover:text-foreground">
                Grounded answers
              </Link>
            </li>
          </ul>
        </div>
        <div>
          <h3 className="eyebrow">Your space</h3>
          <ul className="mt-4 space-y-3 text-sm text-muted-foreground">
            <li>
              <Link href="/signin" className="transition-colors hover:text-foreground">
                Sign in to CourseLens
              </Link>
            </li>
          </ul>
        </div>
      </div>
      <div className="mx-auto mt-10 flex w-[min(100%-2.5rem,74rem)] flex-col gap-2 border-t border-border py-5 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
        <p>© {FOOTER_YEAR} CourseLens</p>
        <p>Learn from the source, not the search.</p>
      </div>
    </footer>
  )
}
