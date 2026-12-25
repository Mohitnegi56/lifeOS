import { useEffect, useRef, useState, type FormEvent } from "react";
import { Check, LoaderCircle, MessageSquarePlus, Send, ShieldCheck, X } from "lucide-react";
import {
  assistantService,
  type AgentApproval,
  type Conversation,
  type ConversationMessage
} from "../services/assistantService";

function approvalDescription(approval: AgentApproval) {
  const { action, payload } = approval;
  const title = payload.title || "Untitled";
  if (action === "create_expense") {
    return `Record expense ${payload.amount ?? ""}: ${title}`;
  }
  if (action === "create_learning_topic") {
    return `Add learning topic: ${title}${payload.subject ? ` (${payload.subject})` : ""}`;
  }
  if (action === "create_task") {
    const details = [payload.priority, payload.due_at ? `due ${payload.due_at}` : null]
      .filter((value): value is string => Boolean(value))
      .join(" · ");
    return `Create task${details ? ` (${details})` : ""}: ${title}`;
  }
  return `Review proposed change: ${title}`;
}

function Assistant() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [approvals, setApprovals] = useState<AgentApproval[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  const loadConversations = async () => {
    try {
      const [items, pending] = await Promise.all([
        assistantService.getConversations(),
        assistantService.getApprovals()
      ]);
      setConversations(items);
      setApprovals(pending);
      if (conversationId === null && items.length > 0) setConversationId(items[0].id);
      setError("");
    } catch {
      setError("Unable to load your assistant conversations.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadConversations();
  }, []);

  useEffect(() => {
    if (conversationId === null) {
      setMessages([]);
      return;
    }
    let active = true;
    assistantService.getMessages(conversationId).then((items) => {
      if (active) setMessages(items);
    }).catch(() => {
      if (active) setError("Unable to load conversation messages.");
    });
    return () => { active = false; };
  }, [conversationId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const newConversation = async () => {
    try {
      const conversation = await assistantService.createConversation();
      setConversations((items) => [conversation, ...items]);
      setConversationId(conversation.id);
      setMessages([]);
      setError("");
    } catch {
      setError("Unable to start a new conversation.");
    }
  };

  const send = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const content = draft.trim();
    if (!content || sending) return;
    setSending(true);
    setError("");
    try {
      let activeId = conversationId;
      if (activeId === null) {
        const conversation = await assistantService.createConversation(content.slice(0, 60));
        activeId = conversation.id;
        setConversationId(activeId);
        setConversations((items) => [conversation, ...items]);
      }
      setDraft("");
      const turn = await assistantService.sendMessage(activeId, content);
      setMessages((items) => [...items, turn.user_message, turn.assistant_message]);
      await loadConversations();
    } catch (requestError) {
      const detail = (
        requestError as { response?: { data?: { detail?: string } } }
      ).response?.data?.detail;
      setError(detail ?? "Assistant couldn't complete that request.");
    } finally {
      setSending(false);
    }
  };

  const resolve = async (approval: AgentApproval, decision: "approve" | "reject") => {
    try {
      await assistantService.resolveApproval(approval.id, decision);
      const [pending, updatedMessages] = await Promise.all([
        assistantService.getApprovals(),
        assistantService.getMessages(approval.conversation_id)
      ]);
      setApprovals(pending);
      if (conversationId === approval.conversation_id) setMessages(updatedMessages);
    } catch {
      setError("Unable to resolve this approval. Refresh and retry.");
    }
  };

  return (
    <div className="grid min-h-[calc(100vh-12rem)] gap-5 lg:grid-cols-[260px_minmax(0,1fr)]">
      <aside className="rounded-2xl border border-slate-200 bg-white p-4">
        <div className="flex items-center justify-between">
          <h1 className="font-semibold text-slate-900">Agentic AI</h1>
          <button type="button" onClick={() => void newConversation()} aria-label="New conversation" className="rounded-lg p-2 text-blue-600 hover:bg-blue-50"><MessageSquarePlus size={18} /></button>
        </div>
        <p className="mb-3 mt-1 text-xs text-slate-500">Supervisor coordinates task, finance, learning, and knowledge agents.</p>
        <p className="mb-3 rounded-lg bg-blue-50 p-2 text-xs text-blue-800">When configured, your message and recent user turns are sent to Groq for agent routing. Otherwise, built-in routing is used. Tool results stay in this app. Do not enter passwords or API keys.</p>
        {loading ? <p className="py-5 text-sm text-slate-500">Loading...</p> : <ul className="space-y-1">
          {conversations.map((conversation) => <li key={conversation.id}>
            <button type="button" onClick={() => setConversationId(conversation.id)} className={`w-full truncate rounded-lg px-3 py-2 text-left text-sm ${conversation.id === conversationId ? "bg-blue-50 font-medium text-blue-700" : "text-slate-600 hover:bg-slate-50"}`}>{conversation.title || `Conversation ${conversation.id}`}</button>
          </li>)}
        </ul>}
        <div className="mt-5 border-t border-slate-100 pt-4">
          <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500"><ShieldCheck size={15} /> Pending approval</h2>
          {approvals.length === 0 ? <p className="mt-2 text-xs text-slate-500">No actions waiting for approval.</p> : <div className="mt-2 space-y-2">
            {approvals.map((approval) => <div key={approval.id} className="rounded-xl border border-amber-200 bg-amber-50 p-3">
              <p className="text-xs text-amber-900">{approvalDescription(approval)}</p>
              <div className="mt-2 flex gap-2">
                <button type="button" onClick={() => void resolve(approval, "approve")} className="flex items-center gap-1 rounded-md bg-emerald-600 px-2 py-1 text-xs font-medium text-white"><Check size={13} /> Approve</button>
                <button type="button" onClick={() => void resolve(approval, "reject")} className="flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700"><X size={13} /> Reject</button>
              </div>
            </div>)}
          </div>}
        </div>
      </aside>

      <section className="flex min-h-[620px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <header className="border-b border-slate-100 px-5 py-4">
          <h2 className="font-semibold text-slate-900">Personal workspace assistant</h2>
          <p className="mt-1 text-xs text-slate-500">Requests that change your data are held for your approval before execution.</p>
        </header>
        {error && <div role="alert" className="mx-5 mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 && <div className="mx-auto mt-12 max-w-lg text-center">
            <p className="text-lg font-semibold text-slate-800">What would you like help with?</p>
            <p className="mt-2 text-sm text-slate-500">Try “give me a workspace overview”, “search my notes for project goals”, “add task: read chapter 4 by Friday”, “record expense: 12.50 groceries”, or “add a learning topic for algebra”.</p>
          </div>}
          {messages.map((message) => <div key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${message.role === "user" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-800"}`}>
              {message.content}
              {message.message_metadata?.agent && <p className={`mt-2 text-[10px] uppercase tracking-wide ${message.role === "user" ? "text-blue-100" : "text-slate-500"}`}>Agent: {message.message_metadata.agent}</p>}
            </div>
          </div>)}
          {sending && <div className="flex items-center gap-2 text-sm text-slate-500"><LoaderCircle className="animate-spin" size={16} /> Agents are working...</div>}
          <div ref={endRef} />
        </div>
        <form onSubmit={send} className="flex gap-2 border-t border-slate-100 p-4">
          <input maxLength={4000} value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Ask about your workspace or request a task..." className="min-w-0 flex-1 rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-blue-500" />
          <button disabled={sending || !draft.trim()} aria-label="Send message" className="rounded-xl bg-blue-600 px-4 text-white disabled:opacity-50"><Send size={18} /></button>
        </form>
      </section>
    </div>
  );
}

export default Assistant;