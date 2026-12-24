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

  useEffect(() => {
    void loadTasks();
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
    </div>
  );
}
