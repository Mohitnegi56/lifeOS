
import {
  CheckCircle2,
  BookOpen,
  Wallet,
  Clock3,
  ArrowUpRight
} from "lucide-react";

const stats = [
  {
    title: "Total Tasks",
    value: "08",
    description: "Tasks in your workspace",
    icon: CheckCircle2,
    color: "bg-blue-100 text-blue-600"
  },
  {
    title: "Learning Goals",
    value: "04",
    description: "Active learning goals",
    icon: BookOpen,
    color: "bg-purple-100 text-purple-600"
  },
  {
    title: "Monthly Expenses",
    value: "₹0",
    description: "Your spending this month",
    icon: Wallet,
    color: "bg-emerald-100 text-emerald-600"
  },
  {
    title: "Pending Tasks",
    value: "05",
    description: "Tasks waiting for you",
    icon: Clock3,
    color: "bg-orange-100 text-orange-600"
  }
];

export default function Dashboard() {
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

          <button className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-200 hover:bg-blue-700">
            + Add New Task
          </button>
        </div>
      </section>

      <section className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => {
          const Icon = stat.icon;

          return (
            <div key={stat.title} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <div className={`rounded-xl p-3 ${stat.color}`}>
                  <Icon size={22} />
                </div>
                <ArrowUpRight size={19} className="text-slate-400" />
              </div>

              <p className="mt-5 text-sm text-slate-500">{stat.title}</p>
              <h3 className="mt-1 text-3xl font-bold text-slate-900">{stat.value}</h3>
              <p className="mt-2 text-xs text-slate-400">{stat.description}</p>
            </div>
          );
        })}
      </section>

      <section className="grid gap-5 xl:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 xl:col-span-2">
          <h3 className="text-lg font-semibold text-slate-900">Today's Priorities</h3>
          <p className="mt-1 text-sm text-slate-500">Your important tasks will appear here.</p>

          <div className="mt-6 flex min-h-48 flex-col items-center justify-center text-center">
            <CheckCircle2 size={38} className="text-slate-300" />
            <p className="mt-3 font-medium text-slate-700">No tasks loaded yet</p>
            <p className="mt-1 text-sm text-slate-400">Connect your task API to display your tasks.</p>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <h3 className="text-lg font-semibold text-slate-900">Learning Activity</h3>
          <p className="mt-1 text-sm text-slate-500">Your learning progress</p>

          <div className="mt-6 flex min-h-48 flex-col items-center justify-center text-center">
            <BookOpen size={38} className="text-slate-300" />
            <p className="mt-3 font-medium text-slate-700">Start learning</p>
            <p className="mt-1 text-sm text-slate-400">Your learning goals will appear here.</p>
          </div>
        </div>
      </section>
    </div>
  );
}
