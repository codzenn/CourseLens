import type { ReactNode } from "react"
import Link from "next/link"
import { ArrowUpRight, Library, UserRound } from "lucide-react"

import { Brand } from "@/components/brand"
import { HowItWorksVideoDialog } from "@/components/how-it-works-video-dialog"
import { SignOutButton } from "@/components/sign-out-button"
import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

function AccountMenu() {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="rounded-full"
          aria-label="Account menu"
        >
          <UserRound />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-44">
        <DropdownMenuLabel>Signed in</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <SignOutButton />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="workspace-layout">
      <aside className="workspace-sidebar fixed inset-y-0 left-0 z-30 hidden w-68 flex-col border-r border-border px-5 py-6 lg:flex">
        <Brand href="/library" />

        <div className="mt-12">
          <p className="eyebrow px-3">Study space</p>
          <nav aria-label="Workspace navigation" className="mt-3 flex flex-col gap-1">
            <Link
              href="/library"
              className="flex items-center gap-3 rounded-xl bg-accent px-3 py-2.5 text-sm font-semibold text-accent-foreground transition-colors hover:bg-accent/75"
            >
              <Library className="size-[1.05rem]" />
              Course library
            </Link>
          </nav>
        </div>

        <div className="mt-auto rounded-2xl border border-border bg-background p-4">
          <span className="grid size-9 place-items-center rounded-xl bg-accent text-primary">
            <span className="font-display text-sm font-semibold">S/V</span>
          </span>
          <p className="mt-3 text-sm font-semibold">Bring your course to life</p>
          <p className="mt-1 text-xs leading-5 text-muted-foreground">
            Add SRT or VTT transcripts, then ask questions grounded in your lessons.
          </p>
          <HowItWorksVideoDialog
            triggerLabel="See how it works"
            triggerClassName="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
          >
            See how it works <ArrowUpRight className="size-3.5" />
          </HowItWorksVideoDialog>
        </div>

        <div className="mt-5 flex items-center justify-between border-t border-border pt-4">
          <span className="text-xs text-muted-foreground">CourseLens workspace</span>
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <AccountMenu />
          </div>
        </div>
      </aside>

      <div className="workspace-content min-h-dvh lg:pl-68">
        <header className="site-header sticky top-0 z-20 flex h-16 items-center justify-between px-4 sm:px-7 lg:hidden">
          <Brand href="/library" />
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <AccountMenu />
          </div>
        </header>
        <main className="min-h-[calc(100dvh-4rem)]">{children}</main>
        <footer className="border-t border-border/80 px-5 py-4 text-center text-xs text-muted-foreground lg:px-10">
          CourseLens · Learn from the source, not the search.
        </footer>
      </div>
    </div>
  )
}
