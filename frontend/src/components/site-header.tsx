import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Brand } from "@/components/brand"

export function SiteHeader() {
  return (
    <header className="site-header fixed inset-x-0 top-0 z-40">
      <nav className="mx-auto flex h-18 w-[min(100%-2.5rem,74rem)] items-center justify-between gap-6">
        <Brand />
        <Link href="/signin" className="marketing-cta marketing-cta-small">
          Open workspace <ArrowUpRight className="size-4" />
        </Link>
      </nav>
    </header>
  )
}
