from collections.abc import Mapping, Sequence
from math import log2
from statistics import fmean
from uuid import UUID

from evaluation.schemas import EvaluationExample, ManualAnswerJudgment


def retrieval_metrics(
    examples: Sequence[EvaluationExample],
    ranked_chunk_ids: Mapping[str, Sequence[UUID]],
    *,
    k: int,
    latencies_ms: Mapping[str, float] | None = None,
    reranking_latencies_ms: Mapping[str, float] | None = None,
) -> dict[str, float | int | None]:
    """Compute binary Recall@K, Precision@K, MRR, NDCG@K and mean latency."""

    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer.")

    recall_values: list[float] = []
    precision_values: list[float] = []
    reciprocal_ranks: list[float] = []
    ndcg_values: list[float] = []
    for example in examples:
        relevant = set(example.relevant_chunk_ids)
        if not relevant:
            continue
        ranked = list(ranked_chunk_ids.get(example.example_id, ()))[:k]
        hits = [chunk_id in relevant for chunk_id in ranked]
        recall_values.append(sum(hits) / len(relevant))
        precision_values.append(sum(hits) / k)
        reciprocal_ranks.append(
            next(
                (1.0 / rank for rank, is_relevant in enumerate(hits, 1) if is_relevant),
                0.0,
            )
        )
        dcg = sum(
            1.0 / log2(rank + 1)
            for rank, is_relevant in enumerate(hits, 1)
            if is_relevant
        )
        ideal_hits = min(len(relevant), k)
        ideal_dcg = sum(1.0 / log2(rank + 1) for rank in range(1, ideal_hits + 1))
        ndcg_values.append(dcg / ideal_dcg if ideal_dcg else 0.0)

    return {
        f"recall@{k}": fmean(recall_values) if recall_values else None,
        f"precision@{k}": fmean(precision_values) if precision_values else None,
        "mrr": fmean(reciprocal_ranks) if reciprocal_ranks else None,
        f"ndcg@{k}": fmean(ndcg_values) if ndcg_values else None,
        "mean_retrieval_latency_ms": _mean_by_ids(latencies_ms),
        "mean_reranking_latency_ms": _mean_by_ids(reranking_latencies_ms),
        "evaluated_positive_queries": len(recall_values),
    }


def answer_quality_metrics(
    examples: Sequence[EvaluationExample],
    judgments: Sequence[ManualAnswerJudgment],
) -> dict[str, float | int | None]:
    """Aggregate citation precision and explicitly human-scored answer quality."""

    examples_by_id = {example.example_id: example for example in examples}
    citation_precisions: list[float] = []
    faithfulness_scores: list[float] = []
    relevance_scores: list[float] = []
    abstention_correctness: list[float] = []

    for judgment in judgments:
        example = examples_by_id.get(judgment.example_id)
        if example is None:
            raise ValueError(f"Unknown evaluation example: {judgment.example_id}.")
        relevant = set(example.relevant_chunk_ids)
        cited = judgment.cited_chunk_ids
        if judgment.abstained:
            if cited:
                citation_precisions.append(0.0)
        else:
            citation_precisions.append(
                sum(chunk_id in relevant for chunk_id in cited) / len(cited)
                if cited
                else 0.0
            )
        faithfulness_scores.append(judgment.faithfulness)
        relevance_scores.append(judgment.answer_relevance)
        abstention_correctness.append(float(judgment.abstention_correct))

    return {
        "citation_precision": _mean(citation_precisions),
        "faithfulness": _mean(faithfulness_scores),
        "answer_relevance": _mean(relevance_scores),
        "abstention_quality": _mean(abstention_correctness),
        "human_judgments": len(judgments),
    }


def abstention_accuracy(
    examples: Sequence[EvaluationExample],
    predicted_abstentions: Mapping[str, bool],
) -> float | None:
    """Measure correctness of system abstention decisions against manual labels."""

    values = [
        float(predicted_abstentions[example.example_id] == example.expected_abstention)
        for example in examples
        if example.example_id in predicted_abstentions
    ]
    return _mean(values)


def _mean(values: Sequence[float]) -> float | None:
    return fmean(values) if values else None


def _mean_by_ids(values: Mapping[str, float] | None) -> float | None:
    if not values:
        return None
    return _mean(list(values.values()))
