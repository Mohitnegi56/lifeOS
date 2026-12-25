from collections.abc import Sequence
from datetime import date
from typing import TypedDict


class LearningRecommendation(TypedDict):
    kind: str
    title: str
    message: str


def recommend_learning_actions(
    topics: Sequence[dict[str, object]],
    overdue_revisions: Sequence[dict[str, object]],
    quiz_averages: Sequence[dict[str, object]],
    today: date,
) -> list[LearningRecommendation]:
    recommendations: list[LearningRecommendation] = []

    for revision in overdue_revisions:
        due_date = revision["scheduled_for"]
        if not isinstance(due_date, date) or due_date >= today:
            continue
        recommendations.append(
            {
                "kind": "revision",
                "title": str(revision["title"]),
                "message": f"Revision scheduled for {due_date} is overdue. Review it today.",
            }
        )

    for quiz in sorted(
        quiz_averages,
        key=lambda item: float(item["average_score"]),
    ):
        score = float(quiz["average_score"])
        if score < 70 and len(recommendations) < 3:
            recommendations.append(
                {
                    "kind": "quiz",
                    "title": str(quiz["title"]),
                    "message": (
                        f"Your average quiz score is {score:.0f}%. "
                        "Review this topic and try another quiz."
                    ),
                }
            )

    active_topics = [
        topic
        for topic in topics
        if topic["status"] != "completed"
    ]
    if active_topics and len(recommendations) < 3:
        topic = min(active_topics, key=lambda item: int(item["progress"]))
        recommendations.append(
            {
                "kind": "topic",
                "title": str(topic["title"]),
                "message": (
                    f"Continue {topic['title']} ({int(topic['progress'])}% complete) "
                    "with a focused study session."
                ),
            }
        )

    if not recommendations and not topics:
        recommendations.append(
            {
                "kind": "getting_started",
                "title": "Start a learning topic",
                "message": "Add a topic to get personalized study and revision suggestions.",
            }
        )
    elif not recommendations and topics:
        recommendations.append(
            {
                "kind": "consistency",
                "title": "Keep your learning streak going",
                "message": "Schedule your next review or study session.",
            }
        )

    return recommendations[:3]