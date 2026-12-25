from collections.abc import Sequence
from datetime import date
from math import hypot

from app.ml.expense_classifier import (
    LabeledExpense,
    predict_expense_category,
)
from app.ml.productivity_clustering import cluster_productivity_points
from app.ml.recommendations import LearningRecommendation, recommend_learning_actions
from app.ml.spending_forecast import evaluate_spending_forecast


MIN_EVALUATION_EXAMPLES = 8
MIN_CLUSTERING_EVALUATION_DAYS = 4
_RECOMMENDATION_PRIORITY = {
    "revision": 0,
    "quiz": 1,
    "topic": 2,
    "getting_started": 3,
    "consistency": 3,
}
_ACTIONABLE_KINDS = {"revision", "quiz", "topic"}


def evaluate_expense_classifier(
    examples: Sequence[LabeledExpense],
) -> dict[str, object]:
    ordered_examples = list(examples)
    if len(ordered_examples) < MIN_EVALUATION_EXAMPLES:
        return {
            "available": False,
            "training_samples": len(ordered_examples),
            "evaluation_samples": 0,
            "accuracy": None,
            "macro_precision": None,
            "macro_recall": None,
            "macro_f1": None,
            "reason": (
                f"At least {MIN_EVALUATION_EXAMPLES} manually categorized "
                "expenses are needed."
            ),
        }

    split_index = max(
        6,
        int(len(ordered_examples) * 0.8),
    )
    if split_index >= len(ordered_examples):
        split_index = len(ordered_examples) - 1
    training = ordered_examples[:split_index]
    evaluation = ordered_examples[split_index:]
    if len({category for _, _, category in training}) < 2:
        return {
            "available": False,
            "training_samples": len(training),
            "evaluation_samples": len(evaluation),
            "accuracy": None,
            "macro_precision": None,
            "macro_recall": None,
            "macro_f1": None,
            "reason": "Training data must include at least two categories.",
        }

    expected = [category for _, _, category in evaluation]
    predicted = [
        predict_expense_category(title, notes, training)["category"]
        for title, notes, _ in evaluation
    ]
    labels = sorted(set(expected) | set(predicted))
    accuracy = sum(
        actual == guess
        for actual, guess in zip(expected, predicted)
    ) / len(expected)
    per_category = []
    for label in labels:
        true_positive = sum(
            actual == label and guess == label
            for actual, guess in zip(expected, predicted)
        )
        false_positive = sum(
            actual != label and guess == label
            for actual, guess in zip(expected, predicted)
        )
        false_negative = sum(
            actual == label and guess != label
            for actual, guess in zip(expected, predicted)
        )
        precision = (
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive
            else 0.0
        )
        recall = (
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative
            else 0.0
        )
        per_category.append(
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )
    macro_f1 = sum(per_category) / len(per_category) if per_category else 0.0
    return {
        "available": True,
        "training_samples": len(training),
        "evaluation_samples": len(evaluation),
        "accuracy": round(accuracy, 4),
        "macro_precision": round(_macro_metric(expected, predicted, labels, "precision"), 4),
        "macro_recall": round(_macro_metric(expected, predicted, labels, "recall"), 4),
        "macro_f1": round(macro_f1, 4),
        "reason": None,
    }


def evaluate_productivity_clustering(
    daily_activity: Sequence[tuple[date, int, int]],
    max_clusters: int = 3,
) -> dict[str, object]:
    points, assignments, centroids = cluster_productivity_points(
        daily_activity,
        max_clusters=max_clusters,
    )
    active_clusters = sorted(set(assignments))
    if len(points) < MIN_CLUSTERING_EVALUATION_DAYS or len(active_clusters) < 2:
        return {
            "available": False,
            "sample_days": len(points),
            "cluster_count": len(active_clusters),
            "silhouette_score": None,
            "inertia": None,
            "balance_ratio": None,
            "reason": (
                f"At least {MIN_CLUSTERING_EVALUATION_DAYS} days with variation "
                "across two clusters are needed for evaluation."
            ),
        }

    cluster_members: dict[int, list[int]] = {}
    for idx, cluster_id in enumerate(assignments):
        cluster_members.setdefault(cluster_id, []).append(idx)

    inertia = sum(
        (points[idx][0] - centroids[cluster_id][0]) ** 2
        + (points[idx][1] - centroids[cluster_id][1]) ** 2
        for idx, cluster_id in enumerate(assignments)
    )

    silhouettes: list[float] = []
    for idx, cluster_id in enumerate(assignments):
        own_indices = cluster_members[cluster_id]
        if len(own_indices) <= 1:
            silhouettes.append(0.0)
            continue
        point = points[idx]
        intra_distance = sum(
            hypot(point[0] - points[other][0], point[1] - points[other][1])
            for other in own_indices
            if other != idx
        ) / (len(own_indices) - 1)
        nearest_other = min(
            sum(
                hypot(point[0] - points[other][0], point[1] - points[other][1])
                for other in other_indices
            )
            / len(other_indices)
            for other_cluster, other_indices in cluster_members.items()
            if other_cluster != cluster_id
        )
        denominator = max(intra_distance, nearest_other)
        silhouettes.append(
            (nearest_other - intra_distance) / denominator
            if denominator > 0
            else 0.0
        )

    sizes = [len(members) for members in cluster_members.values()]
    balance_ratio = min(sizes) / max(sizes) if sizes and max(sizes) > 0 else 0.0
    mean_silhouette = sum(silhouettes) / len(silhouettes) if silhouettes else 0.0
    return {
        "available": True,
        "sample_days": len(points),
        "cluster_count": len(active_clusters),
        "silhouette_score": round(mean_silhouette, 4),
        "inertia": round(inertia, 4),
        "balance_ratio": round(balance_ratio, 4),
        "reason": None,
    }


def evaluate_learning_recommendations(
    topics: Sequence[dict[str, object]],
    overdue_revisions: Sequence[dict[str, object]],
    quiz_averages: Sequence[dict[str, object]],
    today: date,
    recommendations: Sequence[LearningRecommendation] | None = None,
) -> dict[str, object]:
    if not topics and not overdue_revisions and not quiz_averages:
        return {
            "available": False,
            "recommendation_count": 0,
            "overdue_coverage": None,
            "low_score_coverage": None,
            "priority_order_valid": True,
            "diversity_score": None,
            "actionable_ratio": None,
            "reason": "Add learning topics, revisions, or quiz attempts to evaluate recommendations.",
        }

    recs = (
        list(recommendations)
        if recommendations is not None
        else recommend_learning_actions(topics, overdue_revisions, quiz_averages, today)
    )
    if not recs:
        return {
            "available": False,
            "recommendation_count": 0,
            "overdue_coverage": None,
            "low_score_coverage": None,
            "priority_order_valid": True,
            "diversity_score": None,
            "actionable_ratio": None,
            "reason": "No recommendations were generated for evaluation.",
        }

    actionable_overdue = [
        item for item in overdue_revisions
        if isinstance(item.get("scheduled_for"), date) and item["scheduled_for"] < today
    ]
    rec_revisions = [item for item in recs if item["kind"] == "revision"]
    expected_overdue_slots = min(len(actionable_overdue), 3)
    overdue_coverage = (
        min(len(rec_revisions), expected_overdue_slots) / expected_overdue_slots
        if expected_overdue_slots > 0
        else None
    )

    low_scores = [item for item in quiz_averages if float(item["average_score"]) < 70]
    remaining_for_quizzes = max(0, 3 - expected_overdue_slots)
    expected_quiz_slots = min(len(low_scores), remaining_for_quizzes)
    rec_quizzes = [item for item in recs if item["kind"] == "quiz"]
    low_score_coverage = (
        min(len(rec_quizzes), expected_quiz_slots) / expected_quiz_slots
        if expected_quiz_slots > 0
        else None
    )

    ranks = [_RECOMMENDATION_PRIORITY.get(item["kind"], 99) for item in recs]
    priority_order_valid = ranks == sorted(ranks)
    unique_pairs = {(item["kind"], item["title"]) for item in recs}
    diversity_score = len(unique_pairs) / len(recs)
    actionable_count = sum(item["kind"] in _ACTIONABLE_KINDS for item in recs)
    actionable_ratio = actionable_count / len(recs)

    return {
        "available": True,
        "recommendation_count": len(recs),
        "overdue_coverage": round(overdue_coverage, 4) if overdue_coverage is not None else None,
        "low_score_coverage": round(low_score_coverage, 4) if low_score_coverage is not None else None,
        "priority_order_valid": priority_order_valid,
        "diversity_score": round(diversity_score, 4),
        "actionable_ratio": round(actionable_ratio, 4),
        "reason": None,
    }


def evaluate_analytics_models(
    expense_examples: Sequence[LabeledExpense],
    monthly_totals: Sequence[tuple[str, float]],
    daily_activity: Sequence[tuple[date, int, int]] = (),
    learning_inputs: dict[str, object] | None = None,
) -> dict[str, object]:
    learning_data = learning_inputs or {}
    return {
        "expense_categorization": evaluate_expense_classifier(expense_examples),
        "spending_forecast": evaluate_spending_forecast(monthly_totals),
        "productivity_clustering": evaluate_productivity_clustering(daily_activity),
        "learning_recommendations": evaluate_learning_recommendations(
            topics=learning_data.get("topics", ()),  # type: ignore[arg-type]
            overdue_revisions=learning_data.get("overdue_revisions", ()),  # type: ignore[arg-type]
            quiz_averages=learning_data.get("quiz_averages", ()),  # type: ignore[arg-type]
            today=learning_data.get("today", date.today()),  # type: ignore[arg-type]
            recommendations=learning_data.get("recommendations"),  # type: ignore[arg-type]
        ),
    }


def _macro_metric(
    expected: Sequence[str],
    predicted: Sequence[str],
    labels: Sequence[str],
    metric: str,
) -> float:
    values = []
    for label in labels:
        true_positive = sum(
            actual == label and guess == label
            for actual, guess in zip(expected, predicted)
        )
        false_positive = sum(
            actual != label and guess == label
            for actual, guess in zip(expected, predicted)
        )
        false_negative = sum(
            actual == label and guess != label
            for actual, guess in zip(expected, predicted)
        )
        if metric == "precision":
            denominator = true_positive + false_positive
        else:
            denominator = true_positive + false_negative
        values.append(true_positive / denominator if denominator else 0.0)
    return sum(values) / len(values) if values else 0.0