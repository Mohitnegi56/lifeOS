import api from "./api";

export interface AnalyticsDashboard {
  generated_at: string;
  spending_forecast: {
    status: "ready" | "insufficient_history";
    forecast_month: string | null;
    forecast_amount: number | null;
    method: string;
    observed_months: number;
    history: Array<{ month: string; amount: number }>;
  };
  productivity: {
    status: "ready" | "insufficient_variation";
    sample_days: number;
    clusters: Array<{
      label: string;
      days: number;
      average_tasks_completed: number;
      average_study_minutes: number;
    }>;
  };
  learning_recommendations: Array<{
    kind: string;
    title: string;
    message: string;
  }>;
  model_evaluation: {
    expense_categorization: {
      available: boolean;
      training_samples: number;
      evaluation_samples: number;
      accuracy: number | null;
      macro_precision: number | null;
      macro_recall: number | null;
      macro_f1: number | null;
      reason: string | null;
    };
    spending_forecast: {
      available: boolean;
      mae: number | null;
      backtest_months: number;
      reason: string | null;
    };
    productivity_clustering: {
      available: boolean;
      sample_days: number;
      cluster_count: number;
      silhouette_score: number | null;
      inertia: number | null;
      balance_ratio: number | null;
      reason: string | null;
    };
    learning_recommendations: {
      available: boolean;
      recommendation_count: number;
      overdue_coverage: number | null;
      low_score_coverage: number | null;
      priority_order_valid: boolean;
      diversity_score: number | null;
      actionable_ratio: number | null;
      reason: string | null;
    };
  };
}

export const analyticsService = {
  getDashboard: async (): Promise<AnalyticsDashboard> =>
    (await api.get("/analytics/dashboard")).data
};
