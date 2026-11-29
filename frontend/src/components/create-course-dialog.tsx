"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { BookOpen, LoaderCircle, Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { courseApi } from "@/lib/api";

export function CreateCourseDialog() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [sectionTitle, setSectionTitle] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanTitle = title.trim();
    if (!cleanTitle) {
      setError("Give your course a name to continue.");
      return;
    }

    setSaving(true);
    setError(null);
    try {
      const course = await courseApi.createCourse({
        title: cleanTitle,
        description: description.trim() || null,
        sections: sectionTitle.trim()
          ? [{ title: sectionTitle.trim(), position: 0 }]
          : [],
      });
      setOpen(false);
      toast.success("Your course is ready. Add a lesson transcript to begin.");
      router.push(`/courses/${course.id}`);
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not create the course.";
      setError(message);
      toast.error(message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <button className="inline-flex h-11 items-center gap-2 rounded-xl bg-[#4667e8] px-4 text-[13px] font-bold text-white shadow-[0_6px_14px_rgba(70,103,232,0.18)] transition hover:bg-[#3352cc]">
          <Plus size={17} />
          Create course
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-[#172033]/40 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-32px)] max-w-125 -translate-x-1/2 -translate-y-1/2 rounded-3xl border border-[#e9edf3] bg-white p-6 shadow-[0_24px_70px_rgba(26,39,62,0.22)] sm:p-8">
          <div className="mb-6 flex items-start justify-between">
            <div>
              <div className="mb-4 grid size-11 place-items-center rounded-2xl bg-[#edf1ff] text-[#4667e8]">
                <BookOpen size={21} />
              </div>
              <Dialog.Title className="text-xl font-bold tracking-[-0.04em] text-[#202b3a]">
                Create a new course
              </Dialog.Title>
              <Dialog.Description className="mt-1.5 text-[13px] leading-5 text-[#8490a0]">
                Give your learning space a name. You can organize lessons next.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button aria-label="Close dialog" className="grid size-9 place-items-center rounded-xl text-[#8993a1] hover:bg-[#f4f6f9]">
                <X size={18} />
              </button>
            </Dialog.Close>
          </div>

          <form onSubmit={submit} className="space-y-4">
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-[#485567]">Course name</span>
              <input
                autoFocus
                required
                maxLength={255}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="e.g. Introduction to Biology"
                className="h-11 w-full rounded-xl border border-[#e4e8ee] bg-white px-3.5 text-sm text-[#202b3a] placeholder:text-[#b0b8c2] focus:border-[#8398f5] focus:outline-none"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-[#485567]">Description <span className="font-normal text-[#9ba4b1]">· optional</span></span>
              <textarea
                rows={3}
                maxLength={2000}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                placeholder="What are you studying in this course?"
                className="w-full resize-none rounded-xl border border-[#e4e8ee] bg-white px-3.5 py-3 text-sm text-[#202b3a] placeholder:text-[#b0b8c2] focus:border-[#8398f5] focus:outline-none"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-[#485567]">First section <span className="font-normal text-[#9ba4b1]">· optional</span></span>
              <input
                maxLength={255}
                value={sectionTitle}
                onChange={(event) => setSectionTitle(event.target.value)}
                placeholder="e.g. Foundations"
                className="h-11 w-full rounded-xl border border-[#e4e8ee] bg-white px-3.5 text-sm text-[#202b3a] placeholder:text-[#b0b8c2] focus:border-[#8398f5] focus:outline-none"
              />
            </label>

            {error && <p role="alert" className="rounded-xl bg-[#fff1ef] px-3 py-2 text-xs font-medium text-[#b74a3d]">{error}</p>}

            <div className="flex justify-end gap-2 pt-2">
              <Dialog.Close asChild>
                <button type="button" className="h-10 rounded-xl px-4 text-[13px] font-semibold text-[#697688] hover:bg-[#f4f6f9]">
                  Cancel
                </button>
              </Dialog.Close>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#4667e8] px-4 text-[13px] font-bold text-white transition hover:bg-[#3352cc] disabled:cursor-not-allowed disabled:opacity-70"
              >
                {saving ? <LoaderCircle size={15} className="animate-spin" /> : <Plus size={15} />}
                {saving ? "Creating…" : "Create course"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
