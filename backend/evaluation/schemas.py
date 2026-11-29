from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.answering.models import ConversationMessage

QuestionCategory = Literal[
    "direct_factual",
    "conceptual",
    "technical_terminology",
    "multi_lesson",
    "ambiguous",
    "follow_up",
    "absent_from_course",
]


class EvaluationChunk(BaseModel):
    """A stable, manually reviewed evidence unit for benchmark seeding."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: UUID
    lesson_key: str = Field(min_length=1)
    lesson_title: str = Field(min_length=1)
    section_title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    source_cue_sequences: list[int] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_timestamps(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Evaluation chunk end_ms must exceed start_ms.")
        return self


class EvaluationExample(BaseModel):
    """A human-authored retrieval question and relevant chunk IDs."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    example_id: str = Field(min_length=1)
    category: QuestionCategory
    question: str = Field(min_length=1)
    relevant_chunk_ids: list[UUID]
    conversation_history: list[ConversationMessage] = Field(default_factory=list)
    expected_abstention: bool = False

    @model_validator(mode="after")
    def validate_relevance(self):
        if len(set(self.relevant_chunk_ids)) != len(self.relevant_chunk_ids):
            raise ValueError("Relevant chunk IDs must be unique.")
        if self.expected_abstention != (not self.relevant_chunk_ids):
            raise ValueError(
                "Only examples without relevant chunks may expect abstention."
            )
        return self


class ManualAnswerJudgment(BaseModel):
    """Human-verified answer quality labels; these are never auto-generated."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    example_id: str = Field(min_length=1)
    cited_chunk_ids: list[UUID]
    abstained: bool
    faithfulness: float = Field(ge=0, le=1)
    answer_relevance: float = Field(ge=0, le=1)
    abstention_correct: bool


def validate_evaluation_set(
    corpus: list[EvaluationChunk],
    examples: list[EvaluationExample],
) -> None:
    """Validate labels, category coverage, and the cross-lesson reference case."""

    corpus_by_id = {chunk.chunk_id: chunk for chunk in corpus}
    if len(corpus_by_id) != len(corpus):
        raise ValueError("Evaluation corpus chunk IDs must be unique.")
    if len({example.example_id for example in examples}) != len(examples):
        raise ValueError("Evaluation example IDs must be unique.")

    required_categories = set(QuestionCategory.__args__)
    present_categories = {example.category for example in examples}
    missing_categories = required_categories - present_categories
    if missing_categories:
        raise ValueError(
            "Evaluation dataset is missing categories: "
            + ", ".join(sorted(missing_categories))
        )

    for example in examples:
        unknown_ids = set(example.relevant_chunk_ids) - corpus_by_id.keys()
        if unknown_ids:
            raise ValueError(
                f"Unknown relevant chunk IDs in evaluation example "
                f"{example.example_id}."
            )
        if example.category in {"ambiguous", "follow_up"} and not (
            example.conversation_history
        ):
            raise ValueError(
                f"Evaluation example {example.example_id} requires conversation history."
            )
        if example.category == "multi_lesson":
            lesson_keys = {
                corpus_by_id[chunk_id].lesson_key
                for chunk_id in example.relevant_chunk_ids
            }
            if len(lesson_keys) < 2:
                raise ValueError(
                    f"Evaluation example {example.example_id} must reference "
                    "chunks from multiple lessons."
                )
