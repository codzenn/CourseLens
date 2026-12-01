"use client"

import { useEffect, useRef, useState, type ReactNode } from "react"

import { cn } from "cn"

type RevealProps = {
  children: ReactNode
  className?: string
  /** Stagger delay in milliseconds. */
  delay?: number
  as?: "div" | "section" | "li" | "article"
}

/**
 * Scroll-triggered fade/lift. Degrades gracefully when IntersectionObserver is
 * unavailable (e.g. jsdom) so unit tests never crash.
 */
export function Reveal({ children, className, delay = 0, as = "div" }: RevealProps) {
  const ref = useRef<HTMLElement | null>(null)
  const [visible, setVisible] = useState(true)
  const Tag = as

  useEffect(() => {
    const node = ref.current
    if (!node || typeof IntersectionObserver === "undefined") {
      return
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setVisible(true)
            observer.disconnect()
          } else {
            setVisible(false)
          }
        }
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  return (
    <Tag
      ref={ref as never}
      className={cn("reveal", visible && "is-visible", className)}
      style={delay ? ({ "--reveal-delay": `${delay}ms` } as React.CSSProperties) : undefined}
    >
      {children}
    </Tag>
  )
}

type TiltProps = {
  children: ReactNode
  className?: string
  /** Maximum rotation in degrees. */
  intensity?: number
}

/** Pointer-tracked 3D tilt. Disabled for coarse pointers and reduced motion. */
export function Tilt({ children, className, intensity = 10 }: TiltProps) {
  const ref = useRef<HTMLDivElement | null>(null)

  const reset = () => {
    const node = ref.current
    if (node) node.style.transform = "perspective(1000px) rotateX(0deg) rotateY(0deg)"
  }

  const handleMove = (event: React.PointerEvent<HTMLDivElement>) => {
    const node = ref.current
    if (!node) return
    if (event.pointerType !== "mouse") return
    if (typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
    const rect = node.getBoundingClientRect()
    const px = (event.clientX - rect.left) / rect.width - 0.5
    const py = (event.clientY - rect.top) / rect.height - 0.5
    node.style.transform = `perspective(1000px) rotateX(${(-py * intensity).toFixed(2)}deg) rotateY(${(px * intensity).toFixed(2)}deg)`
  }

  return (
    <div
      ref={ref}
      onPointerMove={handleMove}
      onPointerLeave={reset}
      className={cn("tilt-scene", className)}
    >
      {children}
    </div>
  )
}
