import { useEffect, useState, type FormEvent } from "react";
import { Pencil, Plus, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import {
  financeService,
  type Expense,
  type ExpenseInput,
  type MonthlyBudget,
  type MonthlyReport
} from "../services/financeService";

const currentMonth = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
};
const today = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const emptyExpense: ExpenseInput = {
  title: "",
  amount: "",
  category: "",
  transaction_type: "expense",
  payment_method: "",
  transaction_date: today(),
  notes: ""
};
const amount = (value: string | number) => Number(value || 0);
const formatAmount = (value: string | number) => amount(value).toLocaleString(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2
});

function Finance() {
  const [period, setPeriod] = useState(currentMonth());
  const [categories, setCategories] = useState<string[]>([]);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [budgets, setBudgets] = useState<MonthlyBudget[]>([]);
  const [report, setReport] = useState<MonthlyReport | null>(null);
  const [expenseForm, setExpenseForm] = useState<ExpenseInput>(emptyExpense);
  const [budgetCategory, setBudgetCategory] = useState("");
  const [budgetAmount, setBudgetAmount] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [yearText, monthText] = period.split("-");
  const year = Number(yearText);
  const month = Number(monthText);

  const loadData = async () => {
    try {
      const [nextCategories, nextExpenses, nextBudgets, nextReport] = await Promise.all([
        financeService.getCategories(),
        financeService.getExpenses(year, month),
        financeService.getBudgets(year, month),
        financeService.getMonthlyReport(year, month)
      ]);
      setCategories(nextCategories);
      setExpenses(nextExpenses);
      setBudgets(nextBudgets);
      setReport(nextReport);
      setBudgetCategory((selected) => selected || nextCategories[0] || "");
      setError("");
    } catch {
      setError("Unable to load finance data. Check your login and backend.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [period]);

  const saveExpense = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setNotice("");
    try {
      const payload = {
        ...expenseForm,
        category: expenseForm.category || null,
        payment_method: expenseForm.payment_method || null,
        notes: expenseForm.notes || null
      };
      if (editingId === null) {
        await financeService.createExpense(payload);
      } else {
        await financeService.updateExpense(editingId, payload);
      }
      setExpenseForm({ ...emptyExpense, transaction_date: `${yearText}-${monthText}-01` });
      setEditingId(null);
      setNotice(editingId === null ? "Transaction saved." : "Transaction updated.");
      await loadData();
    } catch (requestError) {
      const detail = (
        requestError as { response?: { data?: { detail?: string } } }
      ).response?.data?.detail;
      setError(detail ?? "Unable to save transaction.");
    } finally {
      setBusy(false);
    }
  };

  const editExpense = (expense: Expense) => {
    setEditingId(expense.id);
    setExpenseForm({
      title: expense.title,
      amount: expense.amount,
      category: expense.category,
      transaction_type: expense.transaction_type,
      payment_method: expense.payment_method ?? "",
      transaction_date: expense.transaction_date,
      notes: expense.notes ?? ""
    });
  };

  const deleteExpense = async (expense: Expense) => {
    if (!window.confirm(`Delete "${expense.title}"?`)) return;
    try {
      await financeService.deleteExpense(expense.id);
      await loadData();
    } catch {
      setError("Unable to delete transaction.");
    }
  };

  const suggestCategory = async () => {
    if (!expenseForm.title.trim()) {
      setError("Enter a transaction title before requesting a category suggestion.");
      return;
    }
    try {
      const suggestion = await financeService.classify(
        expenseForm.title,
        expenseForm.notes || undefined
      );
      setExpenseForm({ ...expenseForm, category: suggestion });
      setNotice(`Suggested category: ${suggestion}`);
      setError("");
    } catch {
      setError("Unable to classify this transaction.");
    }
  };

  const saveBudget = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    try {
      await financeService.saveBudget({
        year,
        month,
        category: budgetCategory,
        amount: budgetAmount
      });
      setBudgetAmount("");
      setNotice("Monthly budget saved.");
      await loadData();
    } catch (requestError) {
      const detail = (
        requestError as { response?: { data?: { detail?: string } } }
      ).response?.data?.detail;
      setError(detail ?? "Unable to save monthly budget.");
    } finally {
      setBusy(false);
    }
  };

  const deleteBudget = async (budget: MonthlyBudget) => {
    if (!window.confirm(`Remove the ${budget.category} budget for this month?`)) return;
    try {
      await financeService.deleteBudget(budget.id);
      await loadData();
    } catch {
      setError("Unable to delete budget.");
    }
  };

  const budgetChart = budgets.map((budget) => ({
    category: budget.category,
    budget: amount(budget.amount),
    spent: amount(budget.spent)
  }));
  const categoryChart = (report?.categories ?? []).map((item) => ({
    category: item.category,
    amount: amount(item.amount)
  }));
  const maxCategorySpend = Math.max(
    1,
    ...categoryChart.map((item) => item.amount)
  );
  const maxBudgetValue = Math.max(
    1,
    ...budgetChart.flatMap((item) => [item.budget, item.spent])
  );

  return (
    <div className="space-y-7">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-emerald-600">Phase 4</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">Finance Manager</h1>
          <p className="mt-1 text-sm text-slate-500">Track expenses, budgets, and monthly spending.</p>
        </div>
        <label className="text-sm font-medium text-slate-600">
          Report month
          <input type="month" value={period} onChange={(event) => setPeriod(event.target.value)} className="ml-2 rounded-lg border border-slate-200 bg-white px-3 py-2" />
        </label>
      </header>

      {error && <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {notice && <div role="status" className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700">{notice}</div>}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Expenses", report?.total_expenses ?? "0.00"],
          ["Income", report?.total_income ?? "0.00"],
          ["Net", report?.net ?? "0.00"],
          ["Transactions", report?.transaction_count ?? 0]
        ].map(([label, value]) => (
          <div key={label} className="rounded-2xl border border-slate-200 bg-white p-5">
            <p className="text-sm text-slate-500">{label}</p>
            <p className="mt-2 text-2xl font-bold text-slate-900">{loading ? "—" : label === "Transactions" ? value : formatAmount(value)}</p>
          </div>
        ))}
      </section>

      <section className="grid gap-6 xl:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <form onSubmit={saveExpense} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 font-semibold text-slate-900">
              {editingId === null ? <Plus size={18} /> : <Pencil size={18} />}
              {editingId === null ? "Add transaction" : "Edit transaction"}
            </h2>
            {editingId !== null && <button type="button" onClick={() => { setEditingId(null); setExpenseForm({ ...emptyExpense }); }} className="text-sm text-slate-500">Cancel</button>}
          </div>
          <input required maxLength={200} value={expenseForm.title} onChange={(event) => setExpenseForm({ ...expenseForm, title: event.target.value })} placeholder="What was this transaction for?" className="w-full rounded-lg border border-slate-200 p-3" />
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm text-slate-600">Amount
              <input required type="number" min="0.01" step="0.01" value={expenseForm.amount} onChange={(event) => setExpenseForm({ ...expenseForm, amount: event.target.value })} className="mt-1 w-full rounded-lg border border-slate-200 p-2.5" />
            </label>
            <label className="text-sm text-slate-600">Type
              <select value={expenseForm.transaction_type} onChange={(event) => setExpenseForm({ ...expenseForm, transaction_type: event.target.value as ExpenseInput["transaction_type"] })} className="mt-1 w-full rounded-lg border border-slate-200 p-2.5">
                <option value="expense">Expense</option><option value="income">Income</option>
              </select>
            </label>
            <label className="text-sm text-slate-600">Category
              <select value={expenseForm.category ?? ""} onChange={(event) => setExpenseForm({ ...expenseForm, category: event.target.value })} className="mt-1 w-full rounded-lg border border-slate-200 p-2.5">
                <option value="">Auto classify</option>{categories.map((category) => <option key={category} value={category}>{category}</option>)}
              </select>
            </label>
            <label className="text-sm text-slate-600">Date
              <input required type="date" value={expenseForm.transaction_date} onChange={(event) => setExpenseForm({ ...expenseForm, transaction_date: event.target.value })} className="mt-1 w-full rounded-lg border border-slate-200 p-2.5" />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <input maxLength={50} value={expenseForm.payment_method ?? ""} onChange={(event) => setExpenseForm({ ...expenseForm, payment_method: event.target.value })} placeholder="Payment method (optional)" className="rounded-lg border border-slate-200 p-2.5" />
            <input value={expenseForm.notes ?? ""} onChange={(event) => setExpenseForm({ ...expenseForm, notes: event.target.value })} placeholder="Notes (optional)" className="rounded-lg border border-slate-200 p-2.5" />
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={busy} className="rounded-lg bg-blue-600 px-4 py-2.5 font-medium text-white disabled:opacity-50">{editingId === null ? "Save transaction" : "Save changes"}</button>
            <button type="button" onClick={() => void suggestCategory()} className="flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2.5 text-sm text-slate-700"><Sparkles size={16} /> Suggest category</button>
          </div>
        </form>

        <div className="space-y-5">
          <form onSubmit={saveBudget} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
            <div>
              <h2 className="font-semibold text-slate-900">Monthly category budget</h2>
              <p className="mt-1 text-xs text-slate-500">For {new Date(year, month - 1).toLocaleString(undefined, { month: "long", year: "numeric" })}</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-[1fr_150px_auto]">
              <select required value={budgetCategory} onChange={(event) => setBudgetCategory(event.target.value)} className="rounded-lg border border-slate-200 p-2.5">{categories.map((category) => <option key={category} value={category}>{category}</option>)}</select>
              <input required type="number" min="0.01" step="0.01" value={budgetAmount} onChange={(event) => setBudgetAmount(event.target.value)} placeholder="Budget amount" className="rounded-lg border border-slate-200 p-2.5" />
              <button disabled={busy || !budgetCategory} className="rounded-lg bg-emerald-600 px-4 py-2 font-medium text-white disabled:opacity-50">Save</button>
            </div>
          </form>

          <section className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold text-slate-900">Budget progress</h2>
            {budgets.length === 0 ? <p className="mt-3 text-sm text-slate-500">No budgets set for this month.</p> : <div className="mt-3 space-y-3">
              {budgets.map((budget) => {
                const percent = Math.min(100, amount(budget.spent) / amount(budget.amount) * 100);
                return <div key={budget.id}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span className="font-medium text-slate-700">{budget.category}</span>
                    <span className="text-slate-500">{formatAmount(budget.spent)} / {formatAmount(budget.amount)}
                      <button type="button" onClick={() => void deleteBudget(budget)} aria-label={`Delete ${budget.category} budget`} className="ml-2 text-slate-400 hover:text-red-600"><Trash2 size={14} className="inline" /></button>
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${amount(budget.spent) > amount(budget.amount) ? "bg-red-500" : "bg-emerald-500"}`} style={{ width: `${percent}%` }} /></div>
                </div>;
              })}
            </div>}
          </section>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-900">Spending by category</h2>
          {categoryChart.length === 0 ? <p className="py-12 text-center text-sm text-slate-500">No spending to chart for this month.</p> : <div className="mt-5 space-y-4">
            {categoryChart.map((item) => <div key={item.category}>
              <div className="mb-1 flex justify-between text-sm"><span className="text-slate-700">{item.category}</span><span className="font-medium text-slate-800">{formatAmount(item.amount)}</span></div>
              <div className="h-2.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-blue-600" style={{ width: `${item.amount / maxCategorySpend * 100}%` }} /></div>
            </div>)}
          </div>}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-900">Budget vs. spending</h2>
          {budgetChart.length === 0 ? <p className="py-12 text-center text-sm text-slate-500">Add a category budget to compare spending.</p> : <div className="mt-5 space-y-4">
            {budgetChart.map((item) => <div key={item.category}>
              <div className="mb-1 flex justify-between text-sm"><span className="text-slate-700">{item.category}</span><span className="text-slate-500">{formatAmount(item.spent)} / {formatAmount(item.budget)}</span></div>
              <div className="space-y-1">
                <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-slate-400" style={{ width: `${item.budget / maxBudgetValue * 100}%` }} /></div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${item.spent > item.budget ? "bg-red-500" : "bg-emerald-500"}`} style={{ width: `${item.spent / maxBudgetValue * 100}%` }} /></div>
              </div>
            </div>)}
          </div>}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div><h2 className="font-semibold text-slate-900">Monthly transactions</h2><p className="text-xs text-slate-500">{expenses.length} records · {yearText}-{monthText}</p></div>
          <button type="button" onClick={() => void loadData()} className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600"><RefreshCw size={15} /> Refresh</button>
        </div>
        {loading ? <p className="py-8 text-center text-slate-500">Loading transactions...</p> : expenses.length === 0 ? <p className="py-8 text-center text-sm text-slate-500">No transactions recorded for this month.</p> : <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-b border-slate-100 text-xs uppercase text-slate-400"><tr><th className="py-3">Transaction</th><th>Category</th><th>Date</th><th>Type</th><th className="text-right">Amount</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {expenses.map((expense) => <tr key={expense.id}>
                <td className="py-3 pr-3"><p className="font-medium text-slate-800">{expense.title}</p>{expense.notes && <p className="text-xs text-slate-500">{expense.notes}</p>}</td>
                <td className="pr-3">{expense.category}</td><td className="pr-3">{expense.transaction_date}</td>
                <td><span className={`rounded-full px-2 py-1 text-xs ${expense.transaction_type === "income" ? "bg-emerald-50 text-emerald-700" : "bg-blue-50 text-blue-700"}`}>{expense.transaction_type}</span></td>
                <td className="text-right font-medium">{formatAmount(expense.amount)}</td>
                <td className="pl-3 text-right">
                  <button type="button" onClick={() => editExpense(expense)} aria-label={`Edit ${expense.title}`} className="rounded p-1.5 text-slate-500 hover:bg-slate-100"><Pencil size={16} /></button>
                  <button type="button" onClick={() => void deleteExpense(expense)} aria-label={`Delete ${expense.title}`} className="rounded p-1.5 text-red-500 hover:bg-red-50"><Trash2 size={16} /></button>
                </td>
              </tr>)}
            </tbody>
          </table>
        </div>}
      </section>
    </div>
  );
}

export default Finance;