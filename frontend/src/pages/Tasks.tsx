
import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Circle, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { taskService, type Task, type TaskCreate } from "../services/taskService";

const emptyForm: TaskCreate = {
  title: "",
  description: "",
  priority: "medium",
  due_at: null,
  scheduled_start_at: null,
  scheduled_end_at: null,
  reminder_enabled: false
};

function formatDateTimeLocal(value: string | null | undefined) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (part: number) => String(part).padStart(2, "0");

  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function Tasks() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [dueDateFilter, setDueDateFilter] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editingTask, setEditingTask] = useState<Task | null>(null);

  const [form, setForm] = useState<TaskCreate>(emptyForm);

  const loadTasks = async () => {
    try {
      setLoading(true);
      const data = await taskService.getAll({
        search: search || undefined,
        status: statusFilter ? statusFilter as Task["status"] : undefined,
        priority: priorityFilter ? priorityFilter as Task["priority"] : undefined,
        due_date: dueDateFilter || undefined,
        utc_offset_minutes: dueDateFilter
          ? new Date(`${dueDateFilter}T12:00:00`).getTimezoneOffset()
          : undefined
      });
      setTasks(data);
      setError("");
    } catch {
      setError("Unable to load tasks. Please check your login and backend.");
    } finally {
      setLoading(false);
    }
  };

  const handleEdit = (task: Task) => {
    setEditingTask(task);
    setForm({
      title: task.title,
      description: task.description ?? "",
      priority: task.priority,
      due_at: task.due_at,
      scheduled_start_at: task.scheduled_start_at,
      scheduled_end_at: task.scheduled_end_at,
      reminder_enabled: task.reminder_enabled
    });
    setShowForm(true);
  };

  useEffect(() => {
    loadTasks();
  }, [search, statusFilter, priorityFilter, dueDateFilter]);

  const handleAddTask = () => {
    setEditingTask(null);
    setForm({ ...emptyForm });
    setShowForm(true);
  };

  const handleCancel = () => {
    setEditingTask(null);
    setForm({ ...emptyForm });
    setShowForm(false);
  };

  const handleSave = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    try {
      const taskData = {
        ...form,
        due_at: form.due_at || null,
        scheduled_start_at: form.scheduled_start_at || null,
        scheduled_end_at: form.scheduled_end_at || null,
        reminder_enabled: form.reminder_enabled ?? false
      };

      if (editingTask) {
        await taskService.update(editingTask.id, taskData);
      } else {
        await taskService.create(taskData);
      }

      setForm({ ...emptyForm });
      setEditingTask(null);
      setShowForm(false);
      await loadTasks();
    } catch {
      setError(editingTask ? "Unable to update task." : "Unable to create task.");
    }
  };

  const toggleComplete = async (task: Task) => {
    try {
      await taskService.update(task.id, {
        status: task.status === "completed" ? "pending" : "completed"
      });
      await loadTasks();
    } catch {
      setError("Unable to update task.");
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Are you sure you want to delete this task?")) return;

    try {
      await taskService.delete(id);
      await loadTasks();
    } catch {
      setError("Unable to delete task.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Tasks</h1>
          <p className="mt-1 text-sm text-slate-500">Manage your daily work and priorities.</p>
        </div>

        <button
          onClick={handleAddTask}
          className="flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 font-medium text-white hover:bg-blue-700"
        >
          <Plus size={18} />
          Add Task
        </button>
      </div>
      {error && (
        <div className="rounded-xl bg-red-50 p-3 text-sm text-red-600">{error}</div>
      )}

      {showForm && (
        <form onSubmit={handleSave} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
          <input
            required
            maxLength={200}
            placeholder="Task title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            className="w-full rounded-lg border border-slate-200 p-3 outline-none focus:border-blue-500"
          />

          <textarea
            placeholder="Description (optional)"
            value={form.description ?? ""}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="w-full rounded-lg border border-slate-200 p-3 outline-none focus:border-blue-500"
            rows={3}
          />

          <div className="grid gap-4 sm:grid-cols-2">
            <select
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value as TaskCreate["priority"] })}
              className="rounded-lg border border-slate-200 p-3"
            >
              <option value="low">Low priority</option>
              <option value="medium">Medium priority</option>
              <option value="high">High priority</option>
            </select>

            <label className="text-sm font-medium text-slate-700">
              Deadline
              <input
                type="datetime-local"
                value={formatDateTimeLocal(form.due_at)}
                onChange={(e) => {
                  const dueAt = e.target.value
                    ? new Date(e.target.value).toISOString()
                    : null;
                  setForm({
                    ...form,
                    due_at: dueAt,
                    reminder_enabled: dueAt ? form.reminder_enabled : false
                  });
                }}
                className="mt-2 w-full rounded-lg border border-slate-200 p-3"
              />
            </label>
          </div>

          <label className="flex items-start gap-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={form.reminder_enabled ?? false}
              disabled={!form.due_at}
              onChange={(e) => setForm({ ...form, reminder_enabled: e.target.checked })}
              className="mt-1"
            />
            <span>
              Email me 15 minutes before the deadline
              <span className="mt-1 block text-xs text-slate-500">
                Requires SMTP email settings in the backend.
              </span>
            </span>
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">
              Schedule start
              <input
                type="datetime-local"
                value={formatDateTimeLocal(form.scheduled_start_at)}
                onChange={(e) => setForm({
                  ...form,
                  scheduled_start_at: e.target.value
                    ? new Date(e.target.value).toISOString()
                    : null
                })}
                className="mt-2 w-full rounded-lg border border-slate-200 p-3"
              />
            </label>
            <label className="text-sm font-medium text-slate-700">
              Schedule end
              <input
                type="datetime-local"
                value={formatDateTimeLocal(form.scheduled_end_at)}
                onChange={(e) => setForm({
                  ...form,
                  scheduled_end_at: e.target.value
                    ? new Date(e.target.value).toISOString()
                    : null
                })}
                className="mt-2 w-full rounded-lg border border-slate-200 p-3"
              />
            </label>
          </div>

          <div className="flex gap-3">
            <button type="submit" className="rounded-lg bg-blue-600 px-5 py-2.5 font-medium text-white">
              Save Task
            </button>
            <button type="button" onClick={handleCancel} className="rounded-lg border px-5 py-2.5">
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search tasks..."
          className="rounded-xl border border-slate-200 bg-white px-4 py-3"
        />

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-4 py-3"
        >
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="in_progress">In progress</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>

        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-4 py-3"
        >
          <option value="">All priorities</option>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
        </select>

        <label className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500">
          Due date
          <input
            type="date"
            value={dueDateFilter}
            onChange={(e) => setDueDateFilter(e.target.value)}
            className="min-w-0 flex-1 text-slate-700"
            aria-label="Filter tasks by due date"
          />
        </label>
      </div>

      <div className="space-y-3">
        {loading ? (
          <p className="py-8 text-center text-slate-500">Loading tasks...</p>
        ) : tasks.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white py-12 text-center">
            <Search className="mx-auto mb-3 text-slate-400" size={28} />
            <p className="font-medium text-slate-700">No tasks found</p>
            <p className="mt-1 text-sm text-slate-500">Create a task to get started.</p>
          </div>
        ) : (
          tasks.map((task) => (
            <div key={task.id} className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-3">
                <button type="button" onClick={() => toggleComplete(task)} className="mt-1 text-blue-600" aria-label={`Toggle completion for ${task.title}`}>
                  {task.status === "completed" ? <CheckCircle2 size={21} /> : <Circle size={21} />}
                </button>

                <div>
                  <h3 className={`font-semibold ${task.status === "completed" ? "text-slate-400 line-through" : "text-slate-800"}`}>
                    {task.title}
                  </h3>
                  {task.description && <p className="mt-1 text-sm text-slate-500">{task.description}</p>}
                  <div className="mt-2 flex flex-wrap gap-2 text-xs">
                    <span className="rounded-full bg-blue-50 px-2.5 py-1 text-blue-700">{task.priority}</span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-600">{task.status.replace("_", " ")}</span>
                    {task.due_at && (
                      <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-700">
                        Due: {new Date(task.due_at).toLocaleString()}
                      </span>
                    )}
                    {task.reminder_enabled && (
                      <span className="rounded-full bg-purple-50 px-2.5 py-1 text-purple-700">
                        Email reminder enabled
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1 self-end sm:self-auto">
                <button type="button" onClick={() => handleEdit(task)} aria-label={`Edit ${task.title}`} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100">
                  <Pencil size={18} />
                </button>
                <button type="button" onClick={() => handleDelete(task.id)} aria-label={`Delete ${task.title}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={18} />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default Tasks;
