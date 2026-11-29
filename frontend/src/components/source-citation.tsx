"use client";

import { Clipboard, ClipboardCheck, FileText, Play } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { excerptFromText, formatTimestamp } from "@/lib/format";
import type { SourceReference } from "@/lib/types";

export function SourceCitation({
  source,
  index,
}: {
  source: SourceReference;
  index: number;
}) {
  const [copied, setCopied] = useState(false);
  const start = formatTimestamp(source.start_ms);
  const end = formatTimestamp(source.end_ms);

  async function copyTimestamp() {
    try {
      await navigator.clipboard.writeText(start);
      setCopied(true);
      toast.success(`Copied timestamp ${start}`);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      toast.error("Clipboard access is unavailable. Select and copy the timestamp manually.");
    }
  }

  return (
    <article className="overflow-hidden rounded-xl border border-[#e7ebf1] bg-white">
      <div className="flex items-start gap-3 p-3.5">
        <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-[#edf1ff] text-[10px] font-bold text-[#4c66d3]">
          {index}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-[11px] font-bold text-[#394658]">{source.lesson_title}</p>
          <p className="mt-1 truncate text-[10px] text-[#929cab]">{source.section_title}</p>
        </div>
        <button
          type="button"
          onClick={() => void copyTimestamp()}
          aria-label={`Copy timestamp ${start} from ${source.lesson_title}`}
          className="inline-flex h-7 shrink-0 items-center gap-1.5 rounded-lg border border-[#e9edf3] px-2 text-[10px] font-semibold text-[#667385] transition hover:border-[#cbd5f7] hover:bg-[#f8f9ff] hover:text-[#4667e8]"
        >
          <Play size={10} fill="currentColor" />
          {start}–{end}
          {copied ? <ClipboardCheck size={12} /> : <Clipboard size={11} />}
        </button>
      </div>
      <div className="border-t border-[#f0f2f5] bg-[#fbfcfd] px-3.5 py-3">
        <div className="mb-1.5 flex items-center gap-1.5 text-[9px] font-bold uppercase tracking-widest text-[#9aa4b1]">
          <FileText size={11} /> Transcript excerpt
        </div>
        <blockquote className="text-[11px] leading-[1.7] text-[#637083]">
          {source.excerpt
            ? `“${excerptFromText(source.excerpt)}”`
            : "Transcript excerpt is unavailable for this saved answer."}
        </blockquote>
      </div>
    </article>
  );
}

export function SourceList({ sources }: { sources: SourceReference[] }) {
  if (!sources.length) return null;
  return (
    <section aria-label="Verified lesson sources" className="mt-5">
      <div className="mb-2.5 flex items-center justify-between">
        <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#8994a3]">Sources</p>
        <span className="text-[9px] font-medium text-[#a2aab5]">{sources.length} verified</span>
      </div>
      <div className="grid gap-2">
        {sources.map((source, index) => (
          <SourceCitation key={source.chunk_id} source={source} index={index + 1} />
        ))}
      </div>
    </section>
  );
}
