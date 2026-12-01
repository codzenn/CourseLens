"use client"

import { Check, Copy, ExternalLink, Quote, Timer } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import type { SourceReference } from "@/lib/types"
import { formatTimestamp, formatTimestampRange, resolveVideoLink } from "@/lib/format"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"

function CitationActions({ source }: { source: SourceReference }) {
  const [copied, setCopied] = useState(false)
  const videoLink = resolveVideoLink(source.chunk_metadata ?? {}, source.start_ms)
  const label = formatTimestamp(source.start_ms)

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(label)
      setCopied(true)
      toast.success(`Copied ${label}`)
      setTimeout(() => setCopied(false), 1600)
    } catch {
      toast.error("Could not copy the timestamp.")
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" onClick={() => void copy()}>
        {copied ? <Check /> : <Copy />}
        {label}
      </Button>
      {videoLink ? (
        <Button asChild variant="ghost" size="sm">
          <a href={videoLink} target="_blank" rel="noopener noreferrer">
            <ExternalLink />
            Open at {label}
          </a>
        </Button>
      ) : null}
    </div>
  )
}

export function SourceCitation({ source, index }: { source: SourceReference; index: number }) {
  return (
    <li className="source-citation">
      <div className="flex items-start gap-3">
        <span className="grid size-7 shrink-0 place-items-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
          {index}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="font-medium">{source.lesson_title}</span>
            <span className="text-muted-foreground">·</span>
            <span className="text-sm text-muted-foreground">{source.section_title}</span>
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge variant="secondary">
              <Timer />
              {formatTimestampRange(source.start_ms, source.end_ms)}
            </Badge>
          </div>
          {source.excerpt ? (
            <blockquote className="mt-3 flex gap-2 text-sm leading-6 text-muted-foreground">
              <Quote className="mt-0.5 size-3.5 shrink-0 text-primary/70" />
              <span>{source.excerpt}</span>
            </blockquote>
          ) : null}
          <div className="mt-3">
            <CitationActions source={source} />
          </div>
        </div>
      </div>
    </li>
  )
}

export function CitationList({ sources }: { sources: SourceReference[] }) {
  if (!sources.length) return null
  return (
    <div className="mt-4">
      <p className="eyebrow">Sources</p>
      <ul className="mt-3 flex flex-col gap-3">
        {sources.map((source, index) => (
          <SourceCitation key={source.chunk_id} source={source} index={index + 1} />
        ))}
      </ul>
    </div>
  )
}
