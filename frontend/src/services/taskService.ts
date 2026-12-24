
import api from "./api";

export interface Task {
  id: number;
  user_id: number;
  title: string;
  description: string | null;
  status: "pending" | "in_progress" | "completed" | "cancelled";
  priority: "low" | "medium" | "high";
  due_at: string | null;
  completed_at: string | null;
  created_at: string;
  scheduled_start_at: string | null;
  scheduled_end_at: string | null;
  reminder_enabled: boolean;
  reminder_sent_at: string | null;
}

export interface TaskCreate {
  title: string;
  description?: string | null;
  priority?: "low" | "medium" | "high";
  due_at?: string | null;
  scheduled_start_at?: string | null;
  scheduled_end_at?: string | null;
  reminder_enabled?: boolean;
}

export interface TaskUpdate {
  title?: string;
  description?: string | null;
  status?: Task["status"];
  priority?: Task["priority"];
  due_at?: string | null;
  scheduled_start_at?: string | null;
  scheduled_end_at?: string | null;
  reminder_enabled?: boolean;
}

export interface TaskFilters {
  status?: Task["status"];
  priority?: Task["priority"];
  search?: string;
  due_date?: string;
  utc_offset_minutes?: number;
}

export const taskService = {
  getAll: async (filters?: TaskFilters): Promise<Task[]> => {
    const response = await api.get("/tasks/", { params: filters });
    return response.data;
  },


  getDailySchedule: async (scheduleDate: string): Promise<Task[]> => {
    const response = await api.get("/tasks/schedule/daily", {
      params: { schedule_date: scheduleDate }
    });
    return response.data;
  },


  getById: async (id: number): Promise<Task> => {
    const response = await api.get(`/tasks/${id}`);
    return response.data;
  },

  create: async (data: TaskCreate): Promise<Task> => {
    const response = await api.post("/tasks/", data);
    return response.data;
  },

  update: async (id: number, data: TaskUpdate): Promise<Task> => {
    const response = await api.patch(`/tasks/${id}`, data);
    return response.data;
  },

  delete: async (id: number): Promise<void> => {
    await api.delete(`/tasks/${id}`);
  }
};
