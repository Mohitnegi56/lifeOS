import api from "./api";

export interface Expense {
  id: number;
  user_id: number;
  title: string;
  amount: string;
  category: string;
  transaction_type: "expense" | "income";
  payment_method: string | null;
  transaction_date: string;
  notes: string | null;
  created_at: string;
}

export interface ExpenseInput {
  title: string;
  amount: string;
  category?: string | null;
  transaction_type: "expense" | "income";
  payment_method?: string | null;
  transaction_date: string;
  notes?: string | null;
}

export interface MonthlyBudget {
  id: number;
  user_id: number;
  year: number;
  month: number;
  category: string;
  amount: string;
  spent: string;
}

export interface MonthlyReport {
  year: number;
  month: number;
  total_expenses: string;
  total_income: string;
  net: string;
  transaction_count: number;
  categories: { category: string; amount: string }[];
}

export const financeService = {
  getCategories: async (): Promise<string[]> =>
    (await api.get("/finance/categories")).data,

  getExpenses: async (year: number, month: number): Promise<Expense[]> =>
    (await api.get("/finance/expenses", { params: { year, month } })).data,

  createExpense: async (data: ExpenseInput): Promise<Expense> =>
    (await api.post("/finance/expenses", data)).data,

  updateExpense: async (
    id: number,
    data: Partial<ExpenseInput>
  ): Promise<Expense> =>
    (await api.patch(`/finance/expenses/${id}`, data)).data,

  deleteExpense: async (id: number): Promise<void> => {
    await api.delete(`/finance/expenses/${id}`);
  },

  classify: async (title: string, notes?: string): Promise<string> =>
    (await api.post("/finance/classify", { title, notes })).data.category,

  getBudgets: async (year: number, month: number): Promise<MonthlyBudget[]> =>
    (await api.get("/finance/budgets", { params: { year, month } })).data,

  saveBudget: async (data: {
    year: number;
    month: number;
    category: string;
    amount: string;
  }): Promise<MonthlyBudget> =>
    (await api.put("/finance/budgets", data)).data,

  deleteBudget: async (id: number): Promise<void> => {
    await api.delete(`/finance/budgets/${id}`);
  },

  getMonthlyReport: async (
    year: number,
    month: number
  ): Promise<MonthlyReport> =>
    (await api.get("/finance/reports/monthly", {
      params: { year, month }
    })).data
};
