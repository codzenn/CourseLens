import type { ReactNode } from "react"

import { SiteFooter } from "@/components/site-footer"
import { SiteHeader } from "@/components/site-header"

export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className="marketing-site relative z-10 flex min-h-dvh flex-col">
      <SiteHeader />
      <main className="flex-1 pt-20">{children}</main>
      <SiteFooter />
    </div>
  )
}
