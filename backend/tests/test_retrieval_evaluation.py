import json
from math import log2
from pathlib import Path
from uuid import UUID

import pytest

from evaluation.metrics import (
    abstention_accuracy,
    answer_quality_metrics,
    retrieval_metrics,
)
from evaluation.schemas import (
    EvaluationChunk,
    EvaluationExample,
    ManualAnswerJudgment,
    validate_evaluation_set,
)

DATA_DIR = Path(__file__).parents[1] / "evaluation" / "data"


def _read_dataset(filename, model):
    return [
        model.model_validate(json.loads(line))
        for line in (DATA_DIR / filename).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_curated_fixture_has_manual_labels_for_all_required_question_types():
    corpus = _read_dataset("corpus.jsonl", EvaluationChunk)
    examples = _read_dataset("retrieval_dataset.jsonl", EvaluationExample)

    validate_evaluation_set(corpus, examples)

    assert {example.category for example in examples} == {
        "direct_factual",
        "conceptual",
        "technical_terminology",
        "multi_lesson",
        "ambiguous",
        "follow_up",
        "absent_from_course",
    }


def test_retrieval_metrics_compute_recall_precision_mrr_and_ndcg_at_k():
    first = EvaluationExample(
        example_id="first",
        category="multi_lesson",
        question="Question",
        relevant_chunk_ids=[
            UUID("11111111-1111-4111-8111-111111111111"),
            UUID("22222222-2222-4222-8222-222222222222"),
        ],
    )
    absent = EvaluationExample(
        example_id="absent",
        category="absent_from_course",
        question="Absent",
        relevant_chunk_ids=[],
        expected_abstention=True,
    )
    relevant_first = first.relevant_chunk_ids[0]
    relevant_second = first.relevant_chunk_ids[1]

    result = retrieval_metrics(
        [first, absent],
        {
            "first": [relevant_first, UUID("33333333-3333-4333-8333-333333333333")],
            "absent": [],
        },
        k=2,
        latencies_ms={"first": 10.0, "absent": 30.0},
        reranking_latencies_ms={"first": 2.0, "absent": 4.0},
    )

    assert result["recall@2"] == 0.5
    assert result["precision@2"] == 0.5
    assert result["mrr"] == 1.0
    assert result["ndcg@2"] == pytest.approx(1.0 / (1 + 1 / log2(3)))
    assert result["mean_retrieval_latency_ms"] == 20.0
    assert result["mean_reranking_latency_ms"] == 3.0
    assert relevant_second != relevant_first


def test_answer_metrics_use_explicit_human_judgments():
    example = EvaluationExample(
        example_id="question",
        category="direct_factual",
        question="Question",
        relevant_chunk_ids=[
            UUID("11111111-1111-4111-8111-111111111111"),
        ],
    )
    judgment = ManualAnswerJudgment(
        example_id="question",
        cited_chunk_ids=[
            example.relevant_chunk_ids[0],
            UUID("33333333-3333-4333-8333-333333333333"),
        ],
        abstained=False,
        faithfulness=0.8,
        answer_relevance=1.0,
        abstention_correct=True,
    )

    result = answer_quality_metrics([example], [judgment])

    assert result == {
        "citation_precision": 0.5,
        "faithfulness": 0.8,
        "answer_relevance": 1.0,
        "abstention_quality": 1.0,
        "human_judgments": 1,
    }


def test_abstention_accuracy_compares_only_available_predictions():
    examples = _read_dataset("retrieval_dataset.jsonl", EvaluationExample)
    absent = next(example for example in examples if example.expected_abstention)
    first_positive = next(
        example for example in examples if not example.expected_abstention
    )

    assert (
        abstention_accuracy(
            [absent, first_positive],
            {
                absent.example_id: True,
                first_positive.example_id: False,
            },
        )
        == 1.0
    )


def test_evaluation_set_rejects_non_cross_lesson_multi_lesson_labels():
    corpus = _read_dataset("corpus.jsonl", EvaluationChunk)
    examples = _read_dataset("retrieval_dataset.jsonl", EvaluationExample)
    multi_lesson = next(
        example for example in examples if example.category == "multi_lesson"
    )
    examples[examples.index(multi_lesson)] = multi_lesson.model_copy(
        update={"relevant_chunk_ids": [multi_lesson.relevant_chunk_ids[0]]}
    )

    with pytest.raises(ValueError, match="multiple lessons"):
        validate_evaluation_set(corpus, examples)
