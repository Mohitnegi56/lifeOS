import { useEffect, useState } from "react";
import {
  Bell,
  CheckCircle2,
  LogOut,
  RefreshCw,
  Shield,
  SlidersHorizontal,
  User as UserIcon,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import api from "../services/api";
import { authService, type AuthUser } from "../services/authService";

const PREFERENCES_KEY = "lifeos_preferences";

interface WorkspacePreferences {
  defaultRoute: string;
  compactMode: boolean;
  reminderLeadMinutes: number;
  analyticsAutoRefresh: boolean;
}

const defaultPreferences: WorkspacePreferences = {
  defaultRoute: "/",
  compactMode: false,
  reminderLeadMinutes: 15,
  analyticsAutoRefresh: true,
};

function loadPreferences(): WorkspacePreferences {
  try {
    const raw = localStorage.getItem(PREFERENCES_KEY);
    if (!raw) return defaultPreferences;
    const parsed = JSON.parse(raw) as Partial<WorkspacePreferences>;
    return {
      defaultRoute:
        typeof parsed.defaultRoute === "string"
          ? parsed.defaultRoute
          : defaultPreferences.defaultRoute,
      compactMode:
        typeof parsed.compactMode === "boolean"
          ? parsed.compactMode
          : defaultPreferences.compactMode,
      reminderLeadMinutes:
        typeof parsed.reminderLeadMinutes === "number"
          ? parsed.reminderLeadMinutes
          : defaultPreferences.reminderLeadMinutes,
      analyticsAutoRefresh:
        typeof parsed.analyticsAutoRefresh === "boolean"
          ? parsed.analyticsAutoRefresh
          : defaultPreferences.analyticsAutoRefresh,
    };
  } catch {
    return defaultPreferences;
  }
}

export default function Settings() {
  const navigate = useNavigate();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [preferences, setPreferences] = useState<WorkspacePreferences>(loadPreferences);
  const [savedNotice, setSavedNotice] = useState("");

  const loadProfile = async () => {
    try {
      setLoading(true);
      const response = await api.get<AuthUser>("/auth/me");
      setUser(response.data);
      setError("");
    } catch {
      setError("Unable to load your account profile. Please sign in again.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadProfile();
  }, []);

  const handleSavePreferences = (event: React.FormEvent) => {
    event.preventDefault();
    localStorage.setItem(PREFERENCES_KEY, JSON.stringify(preferences));
    setSavedNotice("Workspace preferences saved locally on this device.");
    window.setTimeout(() => setSavedNotice(""), 3000);
  };

  const handleResetPreferences = () => {
    setPreferences(defaultPreferences);
    localStorage.setItem(PREFERENCES_KEY, JSON.stringify(defaultPreferences));
    setSavedNotice("Preferences reset to defaults.");
    window.setTimeout(() => setSavedNotice(""), 3000);
  };

  const handleSignOut = () => {
    authService.logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm font-medium text-blue-600">CONFIGURATION</p>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-3xl font-bold tracking-tight text-slate-900">
              Settings
            </h2>
            <p className="mt-1 text-slate-500">
              Manage your account details, workspace preferences, and session security.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadProfile()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw size={15} />
            Refresh Profile
          </button>
        </div>
      </section>

      {error && (
        <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-600">
          {error}
        </div>
      )}

      {savedNotice && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700"
        >
          <CheckCircle2 size={16} />
          {savedNotice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-blue-50 p-2.5 text-blue-600">
              <UserIcon size={20} />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-slate-900">Account Profile</h3>
              <p className="text-sm text-slate-500">Your registered LifeOS identity.</p>
            </div>
          </div>

          {loading ? (
            <p className="mt-6 text-sm text-slate-500">Loading account details...</p>
          ) : user ? (
            <dl className="mt-6 space-y-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <dt className="text-slate-500">Full Name</dt>
                <dd className="font-medium text-slate-900">{user.full_name}</dd>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <dt className="text-slate-500">Email Address</dt>
                <dd className="font-medium text-slate-900">{user.email}</dd>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <dt className="text-slate-500">Account Status</dt>
                <dd>
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                      user.is_active
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-red-50 text-red-700"
                    }`}
                  >
                    {user.is_active ? "Active" : "Inactive"}
                  </span>
                </dd>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <dt className="text-slate-500">Workspace ID</dt>
                <dd className="font-mono text-xs text-slate-700">#{user.id}</dd>
              </div>
            </dl>
          ) : (
            <p className="mt-6 text-sm text-slate-500">
              No profile data available.
            </p>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600">
              <SlidersHorizontal size={20} />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-slate-900">
                Workspace Preferences
              </h3>
              <p className="text-sm text-slate-500">
                Customize how LifeOS behaves on this browser.
              </p>
            </div>
          </div>

          <form onSubmit={handleSavePreferences} className="mt-6 space-y-5">
            <div>
              <label
                htmlFor="default-route"
                className="block text-sm font-medium text-slate-700"
              >
                Default Landing Page
              </label>
              <select
                id="default-route"
                value={preferences.defaultRoute}
                onChange={(event) =>
                  setPreferences((prev) => ({
                    ...prev,
                    defaultRoute: event.target.value,
                  }))
                }
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="/">Dashboard</option>
                <option value="/tasks">Tasks</option>
                <option value="/schedule">Schedule</option>
                <option value="/learning">Learning</option>
                <option value="/finance">Finance</option>
                <option value="/knowledge">Knowledge</option>
                <option value="/assistant">AI Assistant</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="reminder-lead"
                className="block text-sm font-medium text-slate-700"
              >
                Preferred Task Reminder Lead Time (minutes)
              </label>
              <input
                id="reminder-lead"
                type="number"
                min={5}
                max={120}
                step={5}
                value={preferences.reminderLeadMinutes}
                onChange={(event) =>
                  setPreferences((prev) => ({
                    ...prev,
                    reminderLeadMinutes: Math.max(
                      5,
                      Math.min(120, Number(event.target.value) || 15)
                    ),
                  }))
                }
                className="mt-1.5 w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <div className="space-y-3">
              <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 p-3">
                <span className="text-sm text-slate-700">
                  Compact layout spacing
                </span>
                <input
                  type="checkbox"
                  checked={preferences.compactMode}
                  onChange={(event) =>
                    setPreferences((prev) => ({
                      ...prev,
                      compactMode: event.target.checked,
                    }))
                  }
                  className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
              </label>

              <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 p-3">
                <span className="text-sm text-slate-700">
                  Auto-refresh dashboard analytics on visit
                </span>
                <input
                  type="checkbox"
                  checked={preferences.analyticsAutoRefresh}
                  onChange={(event) =>
                    setPreferences((prev) => ({
                      ...prev,
                      analyticsAutoRefresh: event.target.checked,
                    }))
                  }
                  className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="submit"
                className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
              >
                Save Preferences
              </button>
              <button
                type="button"
                onClick={handleResetPreferences}
                className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50"
              >
                Reset Defaults
              </button>
            </div>
          </form>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-amber-50 p-2.5 text-amber-600">
              <Bell size={20} />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-slate-900">
                Reminders & AI Privacy
              </h3>
              <p className="text-sm text-slate-500">
                How notifications and local ML features operate.
              </p>
            </div>
          </div>

          <ul className="mt-5 space-y-3 text-sm text-slate-600">
            <li className="rounded-xl bg-slate-50 p-3">
              Task email reminders are sent to your registered email when SMTP is
              configured on the server.
            </li>
            <li className="rounded-xl bg-slate-50 p-3">
              Expense classification, spending forecasts, and productivity
              clustering run locally using your own workspace history.
            </li>
            <li className="rounded-xl bg-slate-50 p-3">
              All AI assistant write proposals (tasks, expenses, learning topics)
              require your explicit approval before saving.
            </li>
          </ul>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-600">
              <Shield size={20} />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-slate-900">
                Session & Security
              </h3>
              <p className="text-sm text-slate-500">
                Manage authentication for this browser session.
              </p>
            </div>
          </div>

          <p className="mt-5 text-sm text-slate-600">
            You are currently authenticated with a bearer token stored in this
            browser. Signing out removes your local session token immediately.
          </p>

          <button
            type="button"
            onClick={handleSignOut}
            className="mt-5 inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm font-semibold text-red-700 hover:bg-red-100"
          >
            <LogOut size={16} />
            Sign Out of This Device
          </button>
        </section>
      </div>
    </div>
  );
}
