import Link from "next/link"
import Image from "next/image"

import { cn } from "cn"

export function Brand({ className, href = "/" }: { className?: string; href?: string }) {
  return (
    <Link href={href} className={cn("group flex items-center gap-2.5", className)}>
      <Image
        src="/courselens-mark.svg"
        alt=""
        aria-hidden="true"
        width={32}
        height={32}
        className="size-8 shrink-0 rounded-[0.7rem] shadow-sm transition-transform duration-200 group-hover:scale-[1.03]"
      />
      <span className="font-heading text-[1.08rem] font-extrabold tracking-[-0.055em]">
        CourseLens
      </span>
    </Link>
  )
}
