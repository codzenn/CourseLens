import { act, render } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { Reveal } from "@/components/motion"

describe("Reveal", () => {
  it("renders content visibly before the intersection observer responds", () => {
    const callbacks: IntersectionObserverCallback[] = []
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(callback: IntersectionObserverCallback) {
          callbacks.push(callback)
        }

        observe() {}
        disconnect() {}
      },
    )

    render(<Reveal>Landing content</Reveal>)

    const reveal = document.querySelector(".reveal")
    expect(reveal).toHaveClass("is-visible")

    act(() => {
      callbacks[0]?.(
        [{ isIntersecting: false } as IntersectionObserverEntry],
        {} as IntersectionObserver,
      )
    })
    expect(reveal).not.toHaveClass("is-visible")

    act(() => {
      callbacks[0]?.(
        [{ isIntersecting: true } as IntersectionObserverEntry],
        {} as IntersectionObserver,
      )
    })
    expect(reveal).toHaveClass("is-visible")
  })
})
