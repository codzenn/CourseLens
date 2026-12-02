import { Brand } from "@/components/brand"

const FOOTER_YEAR = 2026

export function SiteFooter() {
  return (
    <footer className="relative mt-16 border-t border-border bg-card/40">
      <div className="mx-auto flex w-[min(100%-2.5rem,74rem)] flex-col gap-4 py-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-5">
          <Brand />
          <p className="text-xs text-muted-foreground">
            Learn from the source, not the search.
          </p>
        </div>
        <p className="text-xs text-muted-foreground">© {FOOTER_YEAR} CourseLens</p>
      </div>
    </footer>
  )
}
