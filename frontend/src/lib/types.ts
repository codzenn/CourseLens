export type ApiEnvelope<T> = {
  data: T;
};

export type CourseListItem = {
  id: string;
  title: string;
  description: string | null;
};

export type Lesson = {
  id: string;
  title: string;
  position: number;
  original_filename: string;
  source_format: string;
  duration_ms: number | null;
};

export type Section = {
  id: string;
  title: string;
  position: number;
  lessons: Lesson[];
};

export type Course = CourseListItem & {
  sections: Section[];
};

export type IngestionJob = {
  id: string;
  lesson_id: string;
  status: "queued" | "processing" | "succeeded" | "failed";
  progress_percent: number;
  attempts: number;
  max_attempts: number;
  error_message: string | null;
  updated_at: string;
};

export type UploadBatch = {
  jobs: IngestionJob[];
  reused: number;
};

export type SourceReference = {
  chunk_id: string;
  course_id: string;
  course_title: string;
  section_id: string;
  section_title: string;
  lesson_id: string;
  lesson_title: string;
  start_ms: number;
  end_ms: number;
  source_cue_sequences: number[];
  chunk_metadata: Record<string, unknown>;
  excerpt: string;
};

export type GroundedAnswerSection = {
  heading: string;
  content: string;
  sources: SourceReference[];
};

export type GroundedAnswer = {
  answer: string;
  sources: SourceReference[];
  sections: GroundedAnswerSection[];
  abstained: boolean;
};

export type ChatResponse = {
  conversation_id: string;
  answer: GroundedAnswer;
};

export type ChatMessage = {
  id: string;
  sequence_number: number;
  role: "user" | "assistant";
  content: string;
  answer: GroundedAnswer | null;
  created_at: string;
};

export type Conversation = {
  id: string;
  course_id: string;
  created_at: string;
  updated_at: string;
};
