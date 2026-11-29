import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SourceCitation } from "@/components/source-citation";
import type { SourceReference } from "@/lib/types";

const source: SourceReference = {
  chunk_id: "chunk-1",
  course_id: "course-1",
  course_title: "Biology",
  section_id: "section-1",
  section_title: "Cell membranes",
  lesson_id: "lesson-1",
  lesson_title: "Transport across membranes",
  start_ms: 12_345,
  end_ms: 18_000,
  source_cue_sequences: [2, 3],
  chunk_metadata: {},
  excerpt: "The membrane controls which substances enter and leave the cell.",
};

describe("SourceCitation", () => {
  const writeText = vi.fn().mockResolvedValue(undefined);

  beforeEach(() => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
  });

  it("shows verified lesson metadata, precise timestamps, and the transcript excerpt", () => {
    render(<SourceCitation source={source} index={1} />);

    expect(screen.getByText("Transport across membranes")).toBeInTheDocument();
    expect(screen.getByText("Cell membranes")).toBeInTheDocument();
    expect(screen.getByText("00:00:12–00:00:18")).toBeInTheDocument();
    expect(screen.getByText(/The membrane controls which substances/)).toBeInTheDocument();
  });

  it("copies the verified start timestamp on citation interaction", () => {
    render(<SourceCitation source={source} index={1} />);
    fireEvent.click(screen.getByRole("button", { name: /Copy timestamp 00:00:12/ }));
    expect(writeText).toHaveBeenCalledWith("00:00:12");
  });
});
