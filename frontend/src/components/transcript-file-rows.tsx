"use client"

import { FileText, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

export type TranscriptFileRow = {
  title: string
  fileName: string
  size: string
}

export function TranscriptFileRows({
  items,
  onRename,
  onRemove,
}: {
  items: TranscriptFileRow[]
  onRename?: (index: number, title: string) => void
  onRemove?: (index: number) => void
}) {
  return (
    <ul className="divide-y divide-border">
      {items.map((item, index) => (
        <li key={`${item.fileName}-${index}`} className="flex items-center gap-3 p-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground">
            <FileText className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <Input
              value={item.title}
              onChange={(event) => onRename?.(index, event.target.value)}
              readOnly={!onRename}
              aria-label={`Lesson title for ${item.fileName}`}
              className="h-8"
            />
            <p className="mt-1 truncate text-xs text-muted-foreground">
              {item.fileName} · {item.size}
            </p>
          </div>
          {onRemove ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Remove ${item.fileName}`}
              onClick={() => onRemove(index)}
            >
              <Trash2 />
            </Button>
          ) : null}
        </li>
      ))}
    </ul>
  )
}
