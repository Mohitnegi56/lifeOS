
import { useEffect, useState } from "react";
import { CalendarDays, Clock, RefreshCw } from "lucide-react";
import { taskService, type Task } from "../services/taskService";

function getToday() {
  const date = new Date();
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60000)
    .toISOString()
    .slice(0, 10);
}

function Schedule() {
  const [selectedDate, setSelectedDate] = useState(getToday());
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadSchedule = async () => {
    try {
      setLoading(true);
      const data = await taskService.getDailySchedule(selectedDate);
      setTasks(data);
      setError("");
    } catch {
      setError("Unable to load your daily schedule.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSchedule();
  }, [selectedDate]);

  const formatTime = (value: string | null) => {
    if (!value) return "";
    return new Date(value).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit"
    });
  };

  const priorityStyles: Record<string, string> = {
    high: "bg-red-50 text-red-600",
    medium: "bg-amber-50 text-amber-700",
    low: "bg-green-50 text-green-700"
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Daily Schedule</h1>
          <p className="mt-1 text-sm text-slate-500">
            Plan your day, one task at a time.
          </p>
        </div>

        <button
          onClick={loadSchedule}
          className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <CalendarDays className="text-blue-600" size={22} />
          <div>
            <p className="font-semibold text-slate-800">Select date</p>
            <p className="text-xs text-slate-500">View your scheduled tasks</p>
          </div>
        </div>

        <input
          type="date"
          value={selectedDate}
          onChange={(e) => setSelectedDate(e.target.value)}
          className="rounded-lg border border-slate-200 px-4 py-2.5 text-slate-700 outline-none focus:border-blue-500"
        />
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 p-3 text-sm text-red-600">
          {error}
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-5">
        <div className="mb-6 flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">
            Schedule Timeline
          </h2>
          <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
            {tasks.length} tasks
          </span>
        </div>

        {loading ? (
          <p className="py-10 text-center text-slate-500">
            Loading schedule...
          </p>
        ) : tasks.length === 0 ? (
          <div className="py-12 text-center">
            <Clock className="mx-auto mb-3 text-slate-400" size={32} />
            <p className="font-medium text-slate-700">
              No scheduled tasks
            </p>
            <p className="mt-1 text-sm text-slate-500">
              You haven't scheduled anything for this date.
            </p>
          </div>
        ) : (
          <div className="space-y-5">
            {tasks.map((task) => (
              <div key={task.id} className="flex gap-4">
                <div className="w-24 shrink-0 pt-1 text-right">
                  <p className="text-sm font-semibold text-slate-800">
                    {formatTime(task.scheduled_start_at)}
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    {formatTime(task.scheduled_end_at)}
                  </p>
                </div>

                <div className="relative flex flex-1 gap-3 border-l-2 border-blue-200 pb-2 pl-5">
                  <div className="absolute -left-[7px] top-1.5 h-3 w-3 rounded-full border-2 border-blue-600 bg-white" />

                  <div className="w-full rounded-xl border border-slate-100 bg-slate-50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className={`font-semibold ${
                        task.status === "completed"
                          ? "text-slate-400 line-through"
                          : "text-slate-800"
                      }`}>
                        {task.title}
                      </h3>

                      <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                        priorityStyles[task.priority]
                      }`}>
                        {task.priority}
                      </span>
                    </div>

                    {task.description && (
                      <p className="mt-2 text-sm text-slate-500">
                        {task.description}
                      </p>
                    )}

                    <p className="mt-3 text-xs capitalize text-slate-500">
                      Status: {task.status.replace("_", " ")}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default Schedule;
