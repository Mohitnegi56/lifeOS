import { useEffect, useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Clock3,
  ListTodo,
  RefreshCw
} from "lucide-react";
import { Link } from "react-router-dom";
import { taskService, type Task } from "../services/taskService";
import {
  analyticsService,
  type AnalyticsDashboard
} from "../services/analyticsService";

function getLocalDateKey(value: Date) {
  const offset = value.getTimezoneOffset();
  return new Date(value.getTime() - offset * 60000).toISOString().slice(0, 10);
}

const priorityOrder: Record<Task["priority"], number> = {
  high: 0,
  medium: 1,
  low: 2
};

export default function Dashboard() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [analytics, setAnalytics] = useState<AnalyticsDashboard | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [analyticsError, setAnalyticsError] = useState("");

  const loadTasks = async () => {
    try {
      setLoading(true);
      setTasks(await taskService.getAll());
      setError("");
    } catch {
      setError("Unable to load dashboard tasks. Please check your login and backend.");
    } finally {
      setLoading(false);
    }
  };

  const loadAnalytics = async () => {
    try {
      setAnalytics(await analyticsService.getDashboard());
      setAnalyticsError("");
    } catch {
      setAnalyticsError("Unable to load your personalized insights.");
    } finally {
      setAnalyticsLoading(false);
    }
  };

  useEffect(() => {
    void loadTasks();
    void loadAnalytics();
  }, []);

  const todayKey = getLocalDateKey(new Date());
  const activeTasks = tasks.filter(
    (task) => task.status !== "completed" && task.status !== "cancelled"
  );
  const dueTodayCount = activeTasks.filter(
    (task) => task.due_at && getLocalDateKey(new Date(task.due_at)) === todayKey
  ).length;
  const priorityTasks = [...activeTasks]
    .sort((a, b) => {
      const priorityDifference = priorityOrder[a.priority] - priorityOrder[b.priority];
      if (priorityDifference !== 0) return priorityDifference;
      if (!a.due_at) return b.due_at ? 1 : 0;
      if (!b.due_at) return -1;
      return new Date(a.due_at).getTime() - new Date(b.due_at).getTime();
    })
    .slice(0, 5);

  const stats = [
    {
      title: "Total Tasks",
      value: tasks.length,
      description: "Tasks in your workspace",
      icon: ListTodo,
      color: "bg-blue-100 text-blue-600"
    },
    {
      title: "Open Tasks",
      value: activeTasks.length,
      description: "Tasks still in progress",
      icon: Clock3,
      color: "bg-orange-100 text-orange-600"
    },
    {
      title: "Due Today",
      value: dueTodayCount,
      description: "Open tasks due today",
      icon: CalendarDays,
      color: "bg-purple-100 text-purple-600"
    },
    {
      title: "Completed",
      value: tasks.filter((task) => task.status === "completed").length,
      description: "Tasks completed",
      icon: CheckCircle2,
      color: "bg-emerald-100 text-emerald-600"
    }
  ];

  return (
    <div className="space-y-8">
      <section>
        <p className="text-sm font-medium text-blue-600">YOUR PERSONAL WORKSPACE</p>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-3xl font-bold tracking-tight text-slate-900">
              Welcome back!
            </h2>
            <p className="mt-2 text-slate-500">
              Here's an overview of your personal productivity.
            </p>
          </div>

          <Link
            to="/tasks"
            className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-200 hover:bg-blue-700"
          >
            + Add New Task
          </Link>
        </div>
      </section>

      {error && (
        <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-600">
          {error}
        </div>
      )}

      <section className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => {
          const Icon = stat.icon;

          return (
            <div key={stat.title} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <div className={`rounded-xl p-3 ${stat.color}`}>
                  <Icon size={22} />
                </div>
              </div>

              <p className="mt-5 text-sm text-slate-500">{stat.title}</p>
              <h3 className="mt-1 text-3xl font-bold text-slate-900">
                {loading ? "—" : stat.value}
              </h3>
              <p className="mt-2 text-xs text-slate-400">{stat.description}</p>
            </div>
          );
        })}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-semibold text-slate-900">Today's Priorities</h3>
            <p className="mt-1 text-sm text-slate-500">
              Open tasks ordered by priority and deadline.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => void loadTasks()}
              disabled={loading}
              className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw size={15} />
              Refresh
            </button>
            <Link
              to="/tasks"
              className="flex items-center gap-1 text-sm font-medium text-blue-600 hover:text-blue-700"
            >
              All tasks <ArrowRight size={16} />
            </Link>
          </div>
        </div>

        {loading ? (
          <p className="py-8 text-center text-slate-500">Loading tasks...</p>
        ) : priorityTasks.length === 0 ? (
          <div className="py-10 text-center">
            <CheckCircle2 size={36} className="mx-auto text-slate-300" />
            <p className="mt-3 font-medium text-slate-700">No open tasks</p>
            <p className="mt-1 text-sm text-slate-400">
              Add a task to see it in your priorities.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {priorityTasks.map((task) => (
              <div key={task.id} className="flex flex-wrap items-center justify-between gap-3 py-4 first:pt-0 last:pb-0">
                <div>
                  <p className="font-medium text-slate-800">{task.title}</p>
                  <p className="mt-1 text-xs capitalize text-slate-500">
                    {task.status.replace("_", " ")}
                    {task.due_at && ` · Due ${new Date(task.due_at).toLocaleString()}`}
                  </p>
                </div>
                <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium capitalize text-blue-700">
                  {task.priority}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <div>
          <p className="text-sm font-medium text-blue-600">PERSONAL ANALYTICS</p>
          <h3 className="mt-1 text-xl font-semibold text-slate-900">Insights for your workspace</h3>
        </div>
        {analyticsError && (
          <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-600">
            {analyticsError}
          </div>
        )}
        {analyticsLoading ? (
          <p className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
            Calculating your personal insights...
          </p>
        ) : analytics && (
          <div className="grid gap-5 md:grid-cols-2">
            <article className="rounded-2xl border border-slate-200 bg-white p-5">
              <h4 className="font-semibold text-slate-900">Spending forecast</h4>
              {analytics.spending_forecast.forecast_amount === null ? (
                <p className="mt-3 text-sm text-slate-500">
                  Add expenses across three or more months to see a forecast.
                </p>
              ) : (
                <>
                  <p className="mt-3 text-2xl font-bold text-slate-900">
                    {analytics.spending_forecast.forecast_amount.toLocaleString(undefined, {
                      maximumFractionDigits: 2
                    })}
                  </p>
                  <p className="mt-1 text-sm text-slate-500">
                    Estimated for {analytics.spending_forecast.forecast_month} ·{" "}
                    {analytics.spending_forecast.method.replace("_", " ")}
                  </p>
                </>
              )}
              <div className="mt-4 space-y-2">
                {analytics.spending_forecast.history.map((point) => {
                  const maxAmount = Math.max(
                    1,
                    ...analytics.spending_forecast.history.map((item) => item.amount)
                  );
                  return (
                    <div key={point.month} className="grid grid-cols-[4.5rem_1fr_auto] items-center gap-2 text-xs">
                      <span className="text-slate-500">{point.month}</span>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-blue-500"
                          style={{ width: `${Math.min(100, point.amount / maxAmount * 100)}%` }}
                        />
                      </div>
                      <span className="text-slate-700">{point.amount.toLocaleString()}</span>
                    </div>
                  );
                })}
              </div>
            </article>

            <article className="rounded-2xl border border-slate-200 bg-white p-5">
              <h4 className="font-semibold text-slate-900">Productivity patterns</h4>
              {analytics.productivity.clusters.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">
                  Log completed tasks or study sessions on different days to discover patterns.
                </p>
              ) : (
                <>
                  <p className="mt-1 text-xs text-slate-500">
                    Clustering {analytics.productivity.sample_days} days of task and study activity.
                  </p>
                  <ul className="mt-4 space-y-3">
                    {analytics.productivity.clusters.map((cluster) => (
                      <li key={cluster.label} className="flex items-start justify-between gap-3">
                        <div>
                          <p className="text-sm font-medium text-slate-800">{cluster.label}</p>
                          <p className="text-xs text-slate-500">
                            {cluster.average_tasks_completed} tasks · {cluster.average_study_minutes} study minutes per day
                          </p>
                        </div>
                        <span className="shrink-0 rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600">
                          {cluster.days} days
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </article>

            <article className="rounded-2xl border border-slate-200 bg-white p-5">
              <h4 className="font-semibold text-slate-900">Learning recommendations</h4>
              <ul className="mt-3 space-y-3">
                {analytics.learning_recommendations.map((recommendation) => (
                  <li key={`${recommendation.kind}-${recommendation.title}`} className="border-l-2 border-blue-200 pl-3">
                    <p className="text-sm font-medium text-slate-800">{recommendation.title}</p>
                    <p className="mt-1 text-sm text-slate-500">{recommendation.message}</p>
                  </li>
                ))}
              </ul>
              <Link to="/learning" className="mt-4 inline-flex text-sm font-medium text-blue-600 hover:text-blue-700">
                Open Learning Hub <ArrowRight size={16} className="ml-1" />
              </Link>
            </article>

            <article className="rounded-2xl border border-slate-200 bg-white p-5">
              <h4 className="font-semibold text-slate-900">Model evaluation</h4>
              <div className="mt-3 space-y-4 text-sm">
                <div>
                  <p className="font-medium text-slate-700">Expense categorization</p>
                  {analytics.model_evaluation.expense_categorization.available &&
                  analytics.model_evaluation.expense_categorization.accuracy !== null ? (
                    <p className="mt-1 text-slate-500">
                      Accuracy {(analytics.model_evaluation.expense_categorization.accuracy! * 100).toFixed(0)}% on{" "}
                      {analytics.model_evaluation.expense_categorization.evaluation_samples} held-out labels.
                    </p>
                  ) : (
                    <p className="mt-1 text-slate-500">
                      {analytics.model_evaluation.expense_categorization.reason}
                    </p>
                  )}
                </div>
                <div>
                  <p className="font-medium text-slate-700">Spending forecast</p>
                  {analytics.model_evaluation.spending_forecast.available ? (
                    <p className="mt-1 text-slate-500">
                      Backtest average error: {analytics.model_evaluation.spending_forecast.mae?.toLocaleString()} across{" "}
                      {analytics.model_evaluation.spending_forecast.backtest_months} months.
                    </p>
                  ) : (
                    <p className="mt-1 text-slate-500">
                      {analytics.model_evaluation.spending_forecast.reason}
                    </p>
                  )}
                </div>
                <div>
                  <p className="font-medium text-slate-700">Productivity clustering</p>
                  {analytics.model_evaluation.productivity_clustering.available &&
                  analytics.model_evaluation.productivity_clustering.silhouette_score !== null ? (
                    <p className="mt-1 text-slate-500">
                      Silhouette {analytics.model_evaluation.productivity_clustering.silhouette_score.toFixed(2)} across{" "}
                      {analytics.model_evaluation.productivity_clustering.cluster_count} clusters (inertia{" "}
                      {analytics.model_evaluation.productivity_clustering.inertia?.toFixed(2)}).
                    </p>
                  ) : (
                    <p className="mt-1 text-slate-500">
                      {analytics.model_evaluation.productivity_clustering.reason}
                    </p>
                  )}
                </div>
                <div>
                  <p className="font-medium text-slate-700">Learning recommendations</p>
                  {analytics.model_evaluation.learning_recommendations.available ? (
                    <p className="mt-1 text-slate-500">
                      {analytics.model_evaluation.learning_recommendations.recommendation_count} recommendations ·{" "}
                      {analytics.model_evaluation.learning_recommendations.priority_order_valid ? "priority ordered" : "unordered"} ·{" "}
                      actionable {((analytics.model_evaluation.learning_recommendations.actionable_ratio ?? 0) * 100).toFixed(0)}%.
                    </p>
                  ) : (
                    <p className="mt-1 text-slate-500">
                      {analytics.model_evaluation.learning_recommendations.reason}
                    </p>
                  )}
                </div>
              </div>
            </article>
          </div>
        )}
      </section>
    </div>
  );
}
