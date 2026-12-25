from collections.abc import Sequence
from datetime import date
from math import hypot


def cluster_productivity_points(
    daily_activity: Sequence[tuple[date, int, int]],
    max_clusters: int = 3,
) -> tuple[list[tuple[float, float]], list[int], list[tuple[float, float]]]:
    points = [
        (float(max(0, int(tasks_completed))), max(0, int(study_minutes)) / 30)
        for _, tasks_completed, study_minutes in daily_activity
    ]
    unique_points = sorted(set(points), key=lambda point: (sum(point), point[0]))
    if not points or len(unique_points) < 2:
        return points, [], []

    cluster_count = min(max(2, max_clusters), len(unique_points))
    centroids = [
        unique_points[
            round(index * (len(unique_points) - 1) / (cluster_count - 1))
        ]
        for index in range(cluster_count)
    ]

    assignments: list[int] = []
    for _ in range(25):
        assignments = [
            min(
                range(cluster_count),
                key=lambda index: hypot(
                    point[0] - centroids[index][0],
                    point[1] - centroids[index][1],
                ),
            )
            for point in points
        ]
        updated = []
        for cluster_index, centroid in enumerate(centroids):
            members = [
                point
                for point, assignment in zip(points, assignments)
                if assignment == cluster_index
            ]
            updated.append(
                (
                    sum(point[0] for point in members) / len(members),
                    sum(point[1] for point in members) / len(members),
                )
                if members
                else centroid
            )
        if updated == centroids:
            break
        centroids = updated

    assignments = [
        min(
            range(cluster_count),
            key=lambda index: hypot(
                point[0] - centroids[index][0],
                point[1] - centroids[index][1],
            ),
        )
        for point in points
    ]
    return points, assignments, centroids


def cluster_productivity_days(
    daily_activity: Sequence[tuple[date, int, int]],
    max_clusters: int = 3,
) -> dict[str, object]:
    points, assignments, centroids = cluster_productivity_points(
        daily_activity,
        max_clusters=max_clusters,
    )
    if not points or not centroids:
        return {
            "sample_days": len(points),
            "clusters": [],
            "status": "insufficient_variation",
        }

    cluster_count = len(centroids)
    ordered_centers = sorted(
        range(cluster_count),
        key=lambda index: sum(centroids[index]),
    )
    rank_for_cluster = {
        cluster_index: rank
        for rank, cluster_index in enumerate(ordered_centers)
    }
    labels = (
        ("Low activity", "High activity")
        if cluster_count == 2
        else ("Low activity", "Steady activity", "High activity")
    )
    clusters = []
    for cluster_index in ordered_centers:
        members = [
            point
            for point, assignment in zip(points, assignments)
            if assignment == cluster_index
        ]
        if not members:
            continue
        rank = rank_for_cluster[cluster_index]
        clusters.append(
            {
                "label": labels[min(rank, len(labels) - 1)],
                "days": len(members),
                "average_tasks_completed": round(
                    sum(point[0] for point in members) / len(members),
                    1,
                ),
                "average_study_minutes": round(
                    sum(point[1] for point in members) * 30 / len(members),
                    1,
                ),
            }
        )

    return {
        "sample_days": len(points),
        "clusters": clusters,
        "status": "ready" if clusters else "insufficient_variation",
    }