from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class SpendingHistoryPoint(BaseModel):
    month: str
    amount: float


class SpendingForecastResponse(BaseModel):
    status: Literal["ready", "insufficient_history"]
    forecast_month: str | None
    forecast_amount: float | None
    method: str
    observed_months: int
    history: list[SpendingHistoryPoint]


class ProductivityClusterResponse(BaseModel):
    label: str
    days: int
    average_tasks_completed: float
    average_study_minutes: float


class ProductivityResponse(BaseModel):
    status: Literal["ready", "insufficient_variation"]
    sample_days: int
    clusters: list[ProductivityClusterResponse]


class LearningRecommendationResponse(BaseModel):
    kind: str
    title: str
    message: str


class ExpenseModelEvaluationResponse(BaseModel):
    available: bool
    training_samples: int
    evaluation_samples: int
    accuracy: float | None
    macro_precision: float | None
    macro_recall: float | None
    macro_f1: float | None
    reason: str | None


class ForecastModelEvaluationResponse(BaseModel):
    available: bool
    mae: float | None
    backtest_months: int
    reason: str | None


class ProductivityClusteringEvaluationResponse(BaseModel):
    available: bool
    sample_days: int
    cluster_count: int
    silhouette_score: float | None
    inertia: float | None
    balance_ratio: float | None
    reason: str | None


class LearningRecommendationEvaluationResponse(BaseModel):
    available: bool
    recommendation_count: int
    overdue_coverage: float | None
    low_score_coverage: float | None
    priority_order_valid: bool
    diversity_score: float | None
    actionable_ratio: float | None
    reason: str | None


class AnalyticsModelEvaluationResponse(BaseModel):
    expense_categorization: ExpenseModelEvaluationResponse
    spending_forecast: ForecastModelEvaluationResponse
    productivity_clustering: ProductivityClusteringEvaluationResponse
    learning_recommendations: LearningRecommendationEvaluationResponse


class AnalyticsDashboardResponse(BaseModel):
    generated_at: datetime
    spending_forecast: SpendingForecastResponse
    productivity: ProductivityResponse
    learning_recommendations: list[LearningRecommendationResponse]
    model_evaluation: AnalyticsModelEvaluationResponse
