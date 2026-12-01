import Link from "next/link"

import { cn } from "cn"

export function Brand({ className, href = "/" }: { className?: string; href?: string }) {
  return (
    <Link href={href} className={cn("group flex items-center gap-2.5", className)}>
      <span
        aria-hidden
        className="grid size-8 place-items-center rounded-[0.7rem] bg-primary text-primary-foreground shadow-sm"
      >
        <svg viewBox="0 0 24 24" className="size-[1.05rem]" fill="none">
          <path
            d="M4.5 6.5c2.8-.8 5.3-.2 7.5 1.5v10c-2.2-1.7-4.7-2.3-7.5-1.5v-10Zm15 0c-2.8-.8-5.3-.2-7.5 1.5v10c2.2-1.7 4.7-2.3 7.5-1.5v-10Z"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
          <path d="M12 8v10" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      </span>
      <span className="font-heading text-[1.08rem] font-extrabold tracking-[-0.055em]">
        CourseLens
      </span>
    </Link>
  )
}
