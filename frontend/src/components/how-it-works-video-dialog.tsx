"use client"

import { useRef, type ReactNode } from "react"
import { X } from "lucide-react"

import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"

type HowItWorksVideoDialogProps = {
  triggerLabel?: string
  triggerClassName?: string
  children?: ReactNode
}

export function HowItWorksVideoDialog({
  triggerLabel = "See how it works",
  triggerClassName = "marketing-cta-secondary",
  children,
}: HowItWorksVideoDialogProps) {
  const videoRef = useRef<HTMLVideoElement>(null)

  const handleOpenChange = (open: boolean) => {
    if (open) return

    const video = videoRef.current
    if (!video) return

    video.pause()
    video.currentTime = 0
  }

  return (
    <Dialog onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        <button type="button" className={triggerClassName}>
          {children ?? triggerLabel}
        </button>
      </DialogTrigger>
      <DialogContent
        className="w-[calc(100%-2rem)] max-w-5xl gap-0 overflow-hidden border-0 bg-black p-0 text-white sm:max-w-5xl"
        showCloseButton={false}
      >
        <DialogHeader className="sr-only">
          <DialogTitle>How CourseLens works</DialogTitle>
          <DialogDescription>
            Watch a narrated tour of adding transcripts, indexing lessons, and asking questions
            with cited answers.
          </DialogDescription>
        </DialogHeader>
        <div className="relative">
          <video
            ref={videoRef}
            autoPlay
            controls
            playsInline
            preload="metadata"
            className="block aspect-video w-full bg-black"
            aria-label="CourseLens narrated product tour"
          >
            <source src="/videos/courselens-hero.mp4" type="video/mp4" />
            Your browser does not support video playback.
          </video>
          <DialogClose asChild>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Close video"
              className="absolute right-3 top-3 z-10 rounded-full bg-black/55 text-white hover:bg-black/75 hover:text-white"
            >
              <X className="size-4" />
              <span className="sr-only">Close video</span>
            </Button>
          </DialogClose>
        </div>
      </DialogContent>
    </Dialog>
  )
}
