import api from "./api";

export interface Conversation {
  id: number;
  title: string;
  agent_type: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessage {
  id: number;
  role: string;
  content: string;
  created_at: string;
  message_metadata: { agent?: string; approval_id?: number; status?: string } | null;
}

export interface AgentApproval {
  id: number;
  conversation_id: number;
  action: string;
  payload: Record<string, string | null>;
  status: string;
  result: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface AgentTurn {
  conversation: Conversation;
  user_message: ConversationMessage;
  assistant_message: ConversationMessage;
  agents: string[];
  pending_approval_id: number | null;
}

export const assistantService = {
  getConversations: async (): Promise<Conversation[]> =>
    (await api.get("/assistant/conversations")).data,

  createConversation: async (title = "New Conversation"): Promise<Conversation> =>
    (await api.post("/assistant/conversations", { title })).data,

  getMessages: async (conversationId: number): Promise<ConversationMessage[]> =>
    (await api.get(`/assistant/conversations/${conversationId}/messages`)).data,

  sendMessage: async (
    conversationId: number,
    content: string
  ): Promise<AgentTurn> =>
    (await api.post(
      `/assistant/conversations/${conversationId}/messages`,
      { content }
    )).data,

  getApprovals: async (): Promise<AgentApproval[]> =>
    (await api.get("/assistant/approvals")).data,

  resolveApproval: async (
    id: number,
    decision: "approve" | "reject"
  ): Promise<AgentApproval> =>
    (await api.post(`/assistant/approvals/${id}`, { decision })).data
};
