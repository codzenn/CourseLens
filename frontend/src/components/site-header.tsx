import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Brand } from "@/components/brand"

const NAV_LINKS = [
  { href: "/#how-it-works", label: "How it works" },
  { href: "/#why-courselens", label: "Why CourseLens" },
]

export function SiteHeader() {
  return (
    <header className="site-header fixed inset-x-0 top-0 z-40">
      <nav className="mx-auto flex h-18 w-[min(100%-2.5rem,74rem)] items-center justify-between gap-6">
        <Brand />
        <div className="hidden items-center gap-7 md:flex">
          {NAV_LINKS.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              className="text-[0.84rem] font-medium text-muted-foreground transition-colors hover:text-foreground"
            >
              {label}
            </Link>
          ))}
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/signin"
            className="hidden text-sm font-medium text-muted-foreground transition-colors hover:text-foreground sm:block"
          >
            Sign in
          </Link>
          <Link href="/signin" className="marketing-cta marketing-cta-small">
            <span className="hidden min-[420px]:inline">Open workspace</span>
            <span className="min-[420px]:hidden">Sign in</span>
            <ArrowUpRight className="size-4" />
          </Link>
        </div>
      </nav>
    </header>
  )
}
