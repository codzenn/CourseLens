import Link from "next/link";
import { BookOpen, CircleHelp, LayoutDashboard, Sparkles } from "lucide-react";
import type { ReactNode } from "react";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-[#f7f8fa] lg:flex">
      <aside className="hidden w-63.5 shrink-0 border-r border-[#e8ebf0] bg-white lg:flex lg:flex-col">
        <Link href="/" className="flex items-center gap-3 px-7 py-7" aria-label="CourseLens home">
          <span className="grid size-10 place-items-center rounded-[14px] bg-[#edf1ff] text-[#4667e8]">
            <BookOpen size={21} strokeWidth={2.2} />
          </span>
          <span className="text-[17px] font-bold tracking-[-0.04em] text-[#202b3a]">
            Course<span className="text-[#4667e8]">Lens</span>
          </span>
        </Link>

        <div className="px-4 pt-3">
          <p className="px-3 pb-3 text-[10px] font-bold uppercase tracking-[0.16em] text-[#a2aab6]">
            Workspace
          </p>
          <nav aria-label="Main navigation" className="space-y-1">
            <Link
              href="/"
              className="flex h-11 items-center gap-3 rounded-xl bg-[#f0f3ff] px-3 text-[13px] font-semibold text-[#3e5fdf] transition-colors hover:bg-[#e9edff]"
            >
              <LayoutDashboard size={17} />
              Course library
            </Link>
          </nav>
        </div>

        <div className="mt-auto px-5 pb-5">
          <div className="rounded-2xl border border-[#e8ebf0] bg-[#fafbfc] p-4">
            <div className="mb-3 grid size-8 place-items-center rounded-lg bg-[#edf1ff] text-[#4667e8]">
              <Sparkles size={16} />
            </div>
            <p className="text-[12px] font-semibold text-[#303b4b]">Learn with clarity</p>
            <p className="mt-1 text-[11px] leading-5 text-[#8490a0]">
              Answers stay grounded in the lessons you upload.
            </p>
          </div>
          <p className="mt-4 flex items-center gap-2 px-2 text-[10px] font-medium text-[#a0a8b4]">
            <CircleHelp size={13} />
            Private learning workspace
          </p>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <div className="flex h-15 items-center justify-between border-b border-[#e8ebf0] bg-white px-5 lg:hidden">
          <Link href="/" className="flex items-center gap-2.5 font-bold tracking-[-0.04em]">
            <span className="grid size-8 place-items-center rounded-[11px] bg-[#edf1ff] text-[#4667e8]">
              <BookOpen size={17} />
            </span>
            <span>Course<span className="text-[#4667e8]">Lens</span></span>
          </Link>
          <Link href="/" className="text-xs font-semibold text-[#667385]">
            My courses
          </Link>
        </div>
        <main className="min-h-[calc(100vh-60px)] lg:min-h-screen">{children}</main>
      </div>
    </div>
  );
}
