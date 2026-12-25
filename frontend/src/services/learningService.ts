import api from "./api";

export type LearningStatus = "not_started" | "in_progress" | "completed";
export type RevisionStatus = "scheduled" | "completed";

export interface LearningTopic {
  id: number;
  user_id: number;
  title: string;
  subject: string;
  resource_url: string | null;
  description: string | null;
  status: LearningStatus;
  progress: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface LearningTopicInput {
  title: string;
  subject: string;
  resource_url?: string | null;
  description?: string | null;
  progress?: number;
}

export interface LearningProgress {
  topics_total: number;
  topics_completed: number;
  topics_in_progress: number;
  total_session_minutes: number;
  sessions_total: number;
  quiz_attempts: number;
  average_quiz_score: number | null;
}

export interface LearningSession {
  id: number;
  learning_id: number;
  session_date: string;
  duration_minutes: number;
  notes: string | null;
  created_at: string;
}

export interface Revision {
  id: number;
  learning_id: number;
  scheduled_for: string;
  status: RevisionStatus;
  notes: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface QuizQuestion {
  prompt: string;
  choices: string[];
}

export interface LearningQuiz {
  id: number;
  learning_id: number;
  questions: QuizQuestion[];
  created_at: string;
}

export interface QuizAttempt {
  id: number;
  quiz_id: number;
  answers: number[];
  correct_count: number;
  total_questions: number;
  score_percent: number;
  submitted_at: string;
}

export const learningService = {
  getProgress: async (): Promise<LearningProgress> =>
    (await api.get("/learning/progress")).data,

  getTopics: async (): Promise<LearningTopic[]> =>
    (await api.get("/learning/topics")).data,

  createTopic: async (data: LearningTopicInput): Promise<LearningTopic> =>
    (await api.post("/learning/topics", data)).data,

  updateTopic: async (
    id: number,
    data: Partial<LearningTopicInput> & { status?: LearningStatus }
  ): Promise<LearningTopic> =>
    (await api.patch(`/learning/topics/${id}`, data)).data,

  deleteTopic: async (id: number): Promise<void> => {
    await api.delete(`/learning/topics/${id}`);
  },

  getSessions: async (topicId: number): Promise<LearningSession[]> =>
    (await api.get(`/learning/topics/${topicId}/sessions`)).data,

  createSession: async (
    topicId: number,
    data: { session_date: string; duration_minutes: number; notes?: string }
  ): Promise<LearningSession> =>
    (await api.post(`/learning/topics/${topicId}/sessions`, data)).data,

  getRevisions: async (): Promise<Revision[]> =>
    (await api.get("/learning/revisions")).data,

  createRevision: async (
    topicId: number,
    data: { scheduled_for: string; notes?: string }
  ): Promise<Revision> =>
    (await api.post(`/learning/topics/${topicId}/revisions`, data)).data,

  updateRevision: async (
    topicId: number,
    revisionId: number,
    data: { status?: RevisionStatus; scheduled_for?: string }
  ): Promise<Revision> =>
    (await api.patch(
      `/learning/topics/${topicId}/revisions/${revisionId}`,
      data
    )).data,

  deleteRevision: async (topicId: number, revisionId: number): Promise<void> => {
    await api.delete(`/learning/topics/${topicId}/revisions/${revisionId}`);
  },

  generateQuiz: async (
    topicId: number,
    questionCount = 5
  ): Promise<LearningQuiz> =>
    (await api.post(`/learning/topics/${topicId}/quizzes`, {
      question_count: questionCount
    })).data,

  getQuizzes: async (topicId: number): Promise<LearningQuiz[]> =>
    (await api.get(`/learning/topics/${topicId}/quizzes`)).data,

  getAttempts: async (topicId: number): Promise<QuizAttempt[]> =>
    (await api.get(`/learning/topics/${topicId}/attempts`)).data,

  submitQuiz: async (
    quizId: number,
    answers: number[]
  ): Promise<QuizAttempt> =>
    (await api.post(`/learning/quizzes/${quizId}/attempts`, { answers })).data
};
